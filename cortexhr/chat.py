"""CX-09 · Understand HR questions: clean the text, classify the intent, answer from hr_faq, fall back safely.

Pipeline (one scikit-learn Pipeline, saved in models/chat_intent_v1.joblib):
  TextCleaner      lowercase, keep letters/digits, expand slang (pls -> please), fix swapped letters
  TF-IDF           word 1-2 grams + character 2-5 grams (typos and new word forms still share characters)
  LogisticRegression  one probability per intent (33)

Reply rules (HRChatbot.reply), in this order:
  "hi", "thanks", "bye" ...            -> small-talk shortcut (the training data never says "hi")
  salary_of_other                      -> always refused
  a general policy question (no specific words) -> the policy summary (CX-10 fix)
  message almost repeats an FAQ question -> that FAQ's answer (also reaches the 8 FAQs with no intent),
                                         unless the model is sure it is a personal question (CX-10 fix)
  confidence < CONFIDENCE_THRESHOLD    -> polite "not sure" + HR contact (never guess)
  not signed in / role not allowed     -> "please sign in" / polite refusal (e.g. attrition risk is HR / Admin only)
  FAQ intent                           -> the best-matching hr_faq answer for that intent
  personal-data intent                 -> says what it understood (the look-up itself: cortexhr/dialogue.py, CX-10)
  greet / thanks / help / ...          -> the chatbot_responses template
"""
from __future__ import annotations

import collections
import hashlib
import json
import platform
import re
import warnings
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.exceptions import InconsistentVersionWarning
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.pipeline import FeatureUnion, Pipeline

from cortexhr.paths import DATA_DIR, ROOT, load_sheet

MODEL_VERSION = "chat-intent-1.0"
MODELS_DIR = ROOT / "models"
CHAT_FILE = "chat_intent_v1.joblib"
SEED = 42
C = 10.0                        # chosen with grouped cross-validation on the training messages
CONFIDENCE_THRESHOLD = 0.40     # chosen on out-of-fold training predictions: a wrong answer counts 3x a "not sure"
MIN_FAQ_MATCH = 0.20            # how close a message must be to an FAQ question to use that FAQ's own answer
DIRECT_FAQ_MATCH = 0.70         # a message this close to ANY FAQ question gets that answer (45/45 right on training)
HR_CONTACT = "hr@znova-demo.example"
PAYROLL_CONTACT = "payroll@znova-demo.example"
ROLES = ("EMPLOYEE", "HR", "ADMIN")
ANONYMOUS = "ANONYMOUS"       # no login: FAQ and small talk only (CX-10)

# Unmistakable small talk, matched on the WHOLE cleaned message before the model runs ("rules first").
# Needed because the training data never contains "hi", and "hey" appears 112 times as a filler in front of
# other questions ("hey, what is my leave balance"), so the model cannot learn that a lone "hey" is a greeting.
SHORTCUTS = {
    **{w: "greet" for w in ("hi", "hello", "hey", "hi there", "hello there", "hey there", "namaste",
                            "good morning", "good afternoon", "good evening")},
    **{w: "goodbye" for w in ("bye", "goodbye", "good bye", "see you", "bye for now")},
    **{w: "thanks" for w in ("thanks", "thank you", "many thanks", "thanks a lot")},
    **{w: "help" for w in ("help", "menu")},
}

# A question with no specific words ("what is the leave policy") gets the intent's policy summary, not the
# closest FAQ: the closest FAQ to "what is the leave policy" is "What is the MATERNITY leave policy?" (CX-10 fix).
STOP_WORDS = set("a an the is are am was were be do does did i me my we our you your what whats which how who when "
                 "where can could will would should please tell about on of for in to and or any there this that it "
                 "its give show know want need".split())
GENERIC_WORDS = {"policy", "policies", "rule", "rules", "leave", "leaves", "info", "information", "details", "company",
                 "hr", "general", "overview"}


def is_generic(cleaned: str) -> bool:
    return not [w for w in cleaned.split() if w not in STOP_WORDS and w not in GENERIC_WORDS]


FALLBACK_REPLY = (f"Sorry, I am not sure I understood that. Could you say it another way? For anything urgent, "
                  f"write to HR at {HR_CONTACT} (payroll questions: {PAYROLL_CONTACT}).")

LOAD_COUNT = 0      # how many times the chat model was read from disk (the API test checks it stays 1)


# ------------------------------------------------------------------ 1. cleaning
SLANG = {"pls": "please", "plz": "please", "plse": "please", "u": "you", "ur": "your", "thx": "thanks",
         "ty": "thanks", "wfh": "work from home", "sal": "salary", "mgr": "manager", "hr's": "hr"}


def basic_clean(text: str) -> str:
    """Lowercase, '&' -> 'and', keep only letters/digits/apostrophes, one space between words, expand slang."""
    text = str(text).lower().replace("&", " and ")
    text = re.sub(r"[^a-z0-9']+", " ", text)
    return " ".join(SLANG.get(word, word) for word in text.split())


def swapped_letter_versions(word: str) -> list[str]:
    """Every version of `word` with two neighbouring letters swapped back: 'baalnce' -> [..., 'balance', ...]."""
    return [word[:i] + word[i + 1] + word[i] + word[i + 2:] for i in range(len(word) - 1)]


class TextCleaner(BaseEstimator, TransformerMixin):
    """basic_clean() + fix typos made of two swapped neighbouring letters.

    fit() learns the vocabulary (words seen at least `min_count` times in the TRAINING messages). An unknown
    word is replaced only by a known word that differs by one swap ('pasylip' -> 'payslip'). 88 of the 93
    unknown words in the training messages are exactly that kind of typo. Other edits (missing or wrong
    letters) were tried first, but they turned real words into wrong ones ('come' -> 'home', 'rate' -> 'date').
    """

    def __init__(self, fix_typos: bool = True, min_count: int = 2, min_length: int = 4):
        self.fix_typos = fix_typos
        self.min_count = min_count
        self.min_length = min_length

    def fit(self, X, y=None):
        counts = collections.Counter(word for text in X for word in basic_clean(text).split())
        self.vocab_ = {word: n for word, n in counts.items() if n >= self.min_count}
        return self

    def fix_word(self, word: str) -> str:
        if not self.fix_typos or word in self.vocab_ or len(word) < self.min_length or word.isdigit():
            return word
        known = [w for w in swapped_letter_versions(word) if w in self.vocab_]
        return max(known, key=self.vocab_.get) if known else word

    def transform(self, X):
        return [" ".join(self.fix_word(w) for w in basic_clean(text).split()) for text in X]


# ------------------------------------------------------------------ 2. the model
def build_model(C: float = C, fix_typos: bool = True, char_ngrams: bool = True) -> Pipeline:
    """TF-IDF (words + characters) and logistic regression behind the cleaner."""
    features = [("words", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True))]
    if char_ngrams:
        features.append(("chars", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True)))
    return Pipeline([
        ("clean", TextCleaner(fix_typos=fix_typos)),
        ("tfidf", FeatureUnion(features)),
        ("model", LogisticRegression(C=C, max_iter=3000)),
    ])


FILLER_START = ("quick question:", "can you tell me", "i want to know", "hey,", "please", "hi,")
FILLER_END = ("urgently", "please", "thanks", "?", "pls")


def message_core(text: str) -> str:
    """The message without the filler phrases the training data adds ('quick question: ... urgently').
    Used ONLY to group near-copies together in cross-validation, never to change what the model sees."""
    t = str(text).lower().strip()
    changed = True
    while changed:
        changed = False
        for f in FILLER_START:
            if t.startswith(f + " "):
                t, changed = t[len(f):].strip(), True
        for f in FILLER_END:
            if t.endswith(" " + f):
                t, changed = t[: -len(f)].strip(), True
    return basic_clean(t)


def cv_groups(texts) -> np.ndarray:
    """One group number per distinct message core, so copies of a phrase never sit on both sides of a split."""
    return pd.Series([message_core(t) for t in texts]).factorize()[0]


def load_training() -> tuple[list[str], list[str]]:
    df = load_sheet("chatbot_nlu_training")
    return df["text"].astype(str).tolist(), df["intent"].astype(str).tolist()


def load_test() -> tuple[list[str], list[str]]:
    df = load_sheet("chatbot_test_set")
    return df["text"].astype(str).tolist(), df["expected_intent"].astype(str).tolist()


# ------------------------------------------------------------------ 3. replies
# Which hr_faq answers belong to which FAQ intent (from the intent's backend call and the FAQ categories).
FAQ_FOR_INTENT = {
    "hr_policy_leave": ["FAQ-01", "FAQ-02", "FAQ-03", "FAQ-04", "FAQ-05"],
    "working_hours": ["FAQ-06", "FAQ-07", "FAQ-08"],
    "payslip_date": ["FAQ-09"],
    "reimbursement_policy": ["FAQ-22", "FAQ-23"],
    "who_to_contact": ["FAQ-28"],
    "wfh_policy": ["FAQ-21"],
    "notice_period_policy": ["FAQ-18", "FAQ-19"],
    "probation_policy": ["FAQ-20"],
    "insurance_benefits": ["FAQ-24", "FAQ-25"],
    "pf_info": ["FAQ-13", "FAQ-14"],
    "tax_declaration": ["FAQ-15", "FAQ-16", "FAQ-17"],
    "holiday_list": ["FAQ-30"],
    "apply_leave_howto": [],          # no FAQ row: the chatbot_responses answer is used
}

# What a personal-data intent is about, in words (the lookup itself is CX-10).
TOPIC = {
    "leave_balance": "your leave balance", "leave_request_status": "the status of your leave request",
    "payslip_status": "your payslip", "my_manager": "who your manager is", "my_department": "your department",
    "team_members": "your team", "attendance_summary": "your attendance", "unusual_attendance": "unusual days in your attendance",
    "salary_band_query": "a salary band", "attrition_risk_query": "attrition risk", "headcount_forecast": "the headcount forecast",
    "payroll_flags": "payroll flags", "resume_score_request": "scoring a resume",
}


class HRChatbot:
    """Classify a message and choose a safe reply. Built from a saved bundle (see build_bundle)."""

    def __init__(self, bundle: dict):
        self.bundle = bundle
        self.model = bundle["model"]
        self.threshold = bundle["threshold"]
        self.version = bundle["model_version"]
        self.responses = {r["intent"]: r for r in bundle["responses"]}
        self.faq = {f["faq_id"]: f for f in bundle["faq"]}
        cleaner = self.model.named_steps["clean"]
        questions = [self.faq[i]["question"] for i in self.faq]
        self.faq_ids = list(self.faq)
        self.faq_vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4)).fit(cleaner.transform(questions))
        self.faq_matrix = self.faq_vectorizer.transform(cleaner.transform(questions))

    # -- understanding
    def classify(self, message: str) -> dict:
        proba = self.model.predict_proba([message])[0]
        order = np.argsort(proba)[::-1]
        classes = self.model.classes_
        return {"intent": str(classes[order[0]]), "confidence": float(proba[order[0]]),
                "top3": [(str(classes[i]), round(float(proba[i]), 3)) for i in order[:3]],
                "cleaned": self.model.named_steps["clean"].transform([message])[0]}

    def best_faq(self, cleaned: str, intent: str | None = None) -> tuple[str | None, float]:
        """The FAQ question closest to the message (cosine similarity of character n-grams),
        among the intent's FAQs, or among ALL FAQs when intent is None."""
        ids = self.faq_ids if intent is None else FAQ_FOR_INTENT.get(intent, [])
        if not ids:
            return None, 0.0
        sims = cosine_similarity(self.faq_vectorizer.transform([cleaned]), self.faq_matrix)[0]
        score, faq_id = max((sims[self.faq_ids.index(i)], i) for i in ids)
        return faq_id, float(score)

    def understand(self, message: str) -> dict:
        """classify() plus the small-talk shortcuts: what the message is about, before any rule is applied."""
        guess = self.classify(message)
        if guess["cleaned"] in SHORTCUTS:                    # rules first: "hi", "thanks", "bye" ...
            guess |= {"intent": SHORTCUTS[guess["cleaned"]], "confidence": 1.0}
        return guess

    # -- permissions (chatbot_responses: requires_login, allowed_roles)
    def needs_login(self, intent: str) -> bool:
        return str(self.responses.get(intent, {}).get("requires_login")) == "Y"

    def refuse_access(self, intent: str, role: str) -> dict | None:
        """None if `role` may use `intent`, otherwise the polite refusal (reply + source)."""
        if role == ANONYMOUS and self.needs_login(intent):
            return {"reply": f"Please sign in first: I can only look up {TOPIC.get(intent, 'HR records')} for a "
                             f"signed-in employee.", "source": "login_required"}
        allowed = str(self.responses[intent].get("allowed_roles") or "ALL")
        if allowed != "ALL" and role not in [r.strip() for r in allowed.split(",")]:
            who = " and ".join(r.title() if r != "HR" else "HR" for r in allowed.split(","))
            return {"reply": f"Sorry, only {who} users can see {TOPIC.get(intent, 'this')}. "
                             f"If you need it, please ask your HR partner at {HR_CONTACT}.", "source": "not_allowed"}
        return None

    # -- answering
    def reply(self, message: str, user_role: str = "EMPLOYEE") -> dict:
        """One message, no memory and no look-ups (CX-09). The CX-10 dialogue manager (cortexhr/dialogue.py)
        uses understand() and respond() and adds slots, memory and the HR service."""
        return self.respond(self.understand(message), user_role)

    def respond(self, guess: dict, user_role: str = "EMPLOYEE") -> dict:
        role = str(user_role).upper()
        intent, confidence = guess["intent"], guess["confidence"]
        out = {"intent": intent, "confidence": round(confidence, 3), "slots": {}, "fallback": False,
               "model_version": self.version}
        if not guess["cleaned"]:
            return out | {"intent": "fallback", "reply": FALLBACK_REPLY, "source": "fallback", "fallback": True}
        if intent == "salary_of_other" and confidence >= self.threshold:          # privacy first, always
            return out | {"reply": self.responses[intent]["response_template"], "source": "refused"}
        template = self.responses[intent]["response_template"]
        if (intent in FAQ_FOR_INTENT and confidence >= self.threshold and is_generic(guess["cleaned"])
                and "{" not in template):
            return out | {"reply": template, "source": "policy_summary"}
        faq_id, score = self.best_faq(guess["cleaned"])
        confident_lookup = self.needs_login(intent) and confidence >= self.threshold
        if score >= DIRECT_FAQ_MATCH and not confident_lookup:                  # almost repeats an FAQ question
            # (not when the model is sure it is a personal question: "how many casual leaves do I have LEFT"
            #  is the leave balance, not the leave-policy FAQ "how many casual leaves do I get")
            faq_intent = next((i for i, ids in FAQ_FOR_INTENT.items() if faq_id in ids), "hr_faq")
            return out | {"intent": faq_intent, "confidence": round(score, 3), "reply": self.faq[faq_id]["answer"],
                          "source": f"faq:{faq_id}"}
        if confidence < self.threshold:
            return out | {"intent": "fallback", "reply": FALLBACK_REPLY, "source": "fallback", "fallback": True,
                          "best_guess": intent}
        refusal = self.refuse_access(intent, role)
        if refusal:
            return out | refusal
        response = self.responses[intent]
        if intent in FAQ_FOR_INTENT:
            faq_id, score = self.best_faq(guess["cleaned"], intent)
            if faq_id and (score >= MIN_FAQ_MATCH or "{" in response["response_template"]):
                return out | {"reply": self.faq[faq_id]["answer"], "source": f"faq:{faq_id}"}
            return out | {"reply": response["response_template"], "source": "policy_summary"}
        if str(response.get("requires_login")) == "Y":
            return out | {"reply": f"I understood you are asking about {TOPIC[intent]}. I cannot look up HR records "
                                   f"yet, so please check the HR portal or write to {HR_CONTACT}.",
                          "source": "needs_lookup"}
        return out | {"reply": response["response_template"], "source": "template"}


# ------------------------------------------------------------------ 4. build, save, load
def _records(df: pd.DataFrame) -> list[dict]:
    """Plain Python records (no pandas objects inside the saved file, so any pandas version can load it)."""
    return [{k: (None if pd.isna(v) else (v.item() if hasattr(v, "item") else str(v))) for k, v in row.items()}
            for row in df.to_dict(orient="records")]


def build_bundle() -> dict:
    """Fit the final model on ALL training messages and pack everything the chatbot needs."""
    X, y = load_training()
    model = build_model().fit(X, y)
    md5 = hashlib.md5((DATA_DIR / "chatbot_nlu_training.csv").read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    return {
        "model_version": MODEL_VERSION, "model": model, "threshold": CONFIDENCE_THRESHOLD, "C": C, "seed": SEED,
        "trained_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "trained_on": {"sheet": "chatbot_nlu_training", "messages": len(X), "intents": len(set(y)), "csv_md5": md5},
        "library_versions": {"python": platform.python_version(), "scikit-learn": sklearn.__version__,
                             "pandas": pd.__version__, "numpy": np.__version__},
        "responses": _records(load_sheet("chatbot_responses")),
        "faq": _records(load_sheet("hr_faq")),
    }


def save_bundle(models_dir: Path | str = MODELS_DIR) -> dict:
    models_dir = Path(models_dir)
    bundle = build_bundle()
    path = models_dir / CHAT_FILE
    joblib.dump(bundle, path, compress=3)
    info_path = models_dir / "models_info.json"
    info = json.loads(info_path.read_text(encoding="utf-8")) if info_path.exists() else {}
    info["chat"] = {k: bundle[k] for k in ("model_version", "threshold", "C", "seed", "trained_at", "trained_on",
                                         "library_versions")} | {"file": CHAT_FILE, "size_kb": round(path.stat().st_size / 1024)}
    info_path.write_text(json.dumps(info, indent=2), encoding="utf-8")
    return bundle


def load_chatbot(models_dir: Path | str = MODELS_DIR) -> HRChatbot:
    """Read the saved chat model. The API calls this ONCE, at start-up.

    A LogisticRegression pickled by one scikit-learn version can break in another (1.9 -> 1.7 fails with
    "no attribute 'multi_class'"). So when the versions differ, the model is retrained from the same training
    messages with the same settings (about 2 seconds), and /v1/health shows rebuilt_on_load = true."""
    global LOAD_COUNT
    path = Path(models_dir) / CHAT_FILE
    if not path.exists():
        raise FileNotFoundError(f"Missing {path}. Build it with: python -m cortexhr.chat")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", InconsistentVersionWarning)      # handled just below
        bundle = joblib.load(path)
    LOAD_COUNT += 1
    same = bundle["library_versions"]["scikit-learn"] == sklearn.__version__
    if not same:
        X, y = load_training()
        bundle["model"] = build_model(C=bundle["C"]).fit(X, y)
    bundle["loaded_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    bundle["same_library_versions"] = same
    bundle["rebuilt_on_load"] = not same
    return HRChatbot(bundle)


if __name__ == "__main__":
    # Build through the importable module: a pickle remembers where each class lives, and a TextCleaner
    # created here would be saved as "__main__.TextCleaner", which the API could not find when loading.
    import cortexhr.chat as module
    b = module.save_bundle()
    print(f"saved {CHAT_FILE}: {b['model_version']}, {b['trained_on']['messages']} messages, "
          f"{b['trained_on']['intents']} intents, threshold {b['threshold']}")
