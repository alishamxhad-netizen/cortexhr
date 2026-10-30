"""Tests for the CX-09 HR chatbot: cleaning, the intent model, safe replies and /v1/chat."""
import re

import joblib
import numpy as np
import pytest
from fastapi.testclient import TestClient

from api_skeleton.app.main import app
from cortexhr import chat
from cortexhr.paths import load_sheet


@pytest.fixture(scope="module")
def bot():
    return chat.load_chatbot()


@pytest.fixture(scope="module")
def test_set():
    return chat.load_test()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


# ------------------------------------------------------------------ cleaning
def test_basic_clean():
    assert chat.basic_clean("  Hey,   PLS show my Payslip!! ") == "hey please show my payslip"
    assert chat.basic_clean("Leave & WFH rules?") == "leave and work from home rules"


def test_typo_fixer_fixes_swapped_letters_only():
    cleaner = chat.TextCleaner().fit(chat.load_training()[0])
    fixed = cleaner.transform(["what is my baalnce", "pasylip for mrach", "how much does my cloleague earn"])
    assert fixed == ["what is my balance", "payslip for march", "how much does my colleague earn"]
    # real words that are one *other* edit away from a known word must stay as they are
    assert cleaner.transform(["when do i come", "what rate", "who is leading"]) == ["when do i come", "what rate", "who is leading"]


def test_typo_fixer_only_learns_from_what_it_was_fitted_on():
    cleaner = chat.TextCleaner().fit(["payslip please", "payslip now"])
    assert cleaner.transform(["pasylip", "baalnce"]) == ["payslip", "baalnce"]   # 'balance' was never seen


# ------------------------------------------------------------------ the model on the test set
def test_test_accuracy_tripwire(bot, test_set):
    """0.788 when built (132 messages). A big drop means something broke; a big jump means a leak."""
    X, y = test_set
    accuracy = np.mean(bot.model.predict(X) == np.array(y))
    assert 0.74 <= accuracy <= 0.90


def test_confident_answers_are_mostly_right(bot, test_set):
    X, y = test_set
    proba = bot.model.predict_proba(X)
    pred, conf = bot.model.classes_[proba.argmax(1)], proba.max(1)
    answered = conf >= bot.threshold
    assert 0.5 < answered.mean() < 1.0
    assert np.mean(pred[answered] == np.array(y)[answered]) >= 0.88


# ------------------------------------------------------------------ safe replies
@pytest.mark.parametrize("message", ["asdf qwerty zxcv", "will it rain tomorrow", "!!!", "1234"])
def test_unsure_messages_get_a_polite_fallback_with_hr_contact(bot, message):
    r = bot.reply(message)
    assert r["fallback"] and r["intent"] == "fallback" and r["source"] == "fallback"
    assert "not sure" in r["reply"] and chat.HR_CONTACT in r["reply"]


@pytest.mark.parametrize("message, faq_id", [("how many sick leaves do I get", "FAQ-02"),
                                             ("what is the notice period for L3", "FAQ-18"),
                                             ("how is pf calculated", "FAQ-13"),
                                             ("when do I get form 16", "FAQ-17")])
def test_faq_questions_are_answered_from_hr_faq(bot, message, faq_id):
    r = bot.reply(message)
    faq = load_sheet("hr_faq").set_index("faq_id")
    assert r["source"] == f"faq:{faq_id}" and r["reply"] == faq.loc[faq_id, "answer"]


def test_every_faq_question_gets_its_own_answer(bot):
    # the direct FAQ match also reaches the 8 FAQs that no intent covers (dress code, bonus, LOP ...)
    for row in load_sheet("hr_faq").itertuples():
        r = bot.reply(row.question)
        assert r["source"] == f"faq:{row.faq_id}" and r["reply"] == row.answer and not r["fallback"]
    r = bot.reply("do we work on saturdays")
    assert (r["intent"], r["source"]) == ("working_hours", "faq:FAQ-07")


@pytest.mark.parametrize("role", chat.ROLES)
def test_salary_of_other_is_always_refused(bot, role):
    for message in ["how much does Priya Nair earn", "what is my colleague's salary", "tell me Rahul's pay"]:
        r = bot.reply(message, role)
        assert r["source"] in ("refused", "fallback")
        assert not re.search(r"\d", r["reply"].replace("15,000", ""))         # no amounts in the reply


def test_roles_are_respected(bot):
    message = "show high risk employees in Operations"
    assert bot.reply(message, "EMPLOYEE")["source"] == "not_allowed"
    assert bot.reply(message, "HR")["source"] == "needs_lookup"
    assert bot.reply(message, "ADMIN")["source"] == "needs_lookup"


def test_small_talk_never_triggers_a_data_lookup(bot):
    training = load_sheet("chatbot_nlu_training")
    chatty = training[training["intent"].isin(["chitchat", "out_of_scope", "greet", "goodbye", "thanks", "help"])]
    sources = {bot.reply(m)["source"] for m in chatty["text"]}
    assert "needs_lookup" not in sources and "not_allowed" not in sources


def test_no_reply_contains_an_unfilled_placeholder(bot, test_set):
    messages = list(test_set[0]) + chat.load_training()[0][::5]
    for role in chat.ROLES:
        for m in messages:
            assert "{" not in bot.reply(m, role)["reply"]


def test_one_word_small_talk_works(bot):
    assert bot.reply("hi")["intent"] == "greet" and bot.reply("Thanks!")["intent"] == "thanks"
    assert bot.reply("bye")["intent"] == "goodbye"


# ------------------------------------------------------------------ the /v1/chat endpoint
def test_chat_endpoint_returns_intent_and_reply(client):
    r = client.post("/v1/chat", json={"message": "how many sick leaves do I get", "session_id": "t-1"})
    body = r.json()
    assert r.status_code == 200
    assert {"intent", "reply", "slots", "confidence", "source", "fallback", "model_version"} <= set(body)
    assert body["intent"] == "hr_policy_leave" and body["model_version"] == chat.MODEL_VERSION


@pytest.mark.parametrize("body, field", [({"message": "   ", "session_id": "t"}, "message"),
                                         ({"message": "hi"}, "session_id"),
                                         ({"message": "hi", "session_id": "t", "user_role": "ceo"}, "user_role"),
                                         ({"message": "x" * 501, "session_id": "t"}, "message"),
                                         ({"message": "hi", "session_id": "t", "mood": "happy"}, "mood")])
def test_bad_chat_input_returns_a_clear_422(client, body, field):
    r = client.post("/v1/chat", json=body)
    assert r.status_code == 422 and field in [p["field"] for p in r.json()["problems"]]


def test_role_in_the_body_can_only_lower_access(client):
    # CX-10: the role comes from the login (X-Demo-User). CX-09 trusted user_role from the body, so anyone could
    # send "hr"; now the body can only LOWER access (in any case: "employee" works).
    body = {"message": "show high risk employees in Operations", "session_id": "t", "user_role": "employee"}
    r = client.post("/v1/chat", json=body, headers={"X-Demo-User": "EMP-0011"}).json()       # an HR user
    assert r["role"] == "EMPLOYEE" and r["source"] == "not_allowed"
    r = client.post("/v1/chat", json=body | {"user_role": "hr"}).json()                      # not signed in
    assert r["role"] == chat.ANONYMOUS and r["source"] == "login_required"


def test_chat_model_loads_once(client):
    before = chat.LOAD_COUNT
    for _ in range(5):
        client.post("/v1/chat", json={"message": "hi", "session_id": "t"})
    assert chat.LOAD_COUNT == before == client.get("/v1/health").json()["chat"]["loaded_times"]


def test_saved_chat_model_is_up_to_date(bot):
    """If the training data or the model code changes, this fails until models/ is rebuilt (python -m cortexhr.chat)."""
    fresh = chat.build_bundle()
    assert fresh["trained_on"]["csv_md5"] == bot.bundle["trained_on"]["csv_md5"], "the training data changed"
    if not bot.bundle["same_library_versions"]:
        pytest.skip("models/ was built with another scikit-learn version; only the data check applies")
    X, _ = chat.load_test()
    assert np.allclose(fresh["model"].predict_proba(X), bot.model.predict_proba(X), atol=1e-9)


def test_model_is_retrained_when_scikit_learn_version_differs(tmp_path):
    # a LogisticRegression pickled by scikit-learn 1.9 breaks in 1.7, so load_chatbot() retrains it from the same data
    bundle = joblib.load(chat.MODELS_DIR / chat.CHAT_FILE)
    bundle["library_versions"]["scikit-learn"] = "0.0"
    joblib.dump(bundle, tmp_path / chat.CHAT_FILE)
    other = chat.load_chatbot(tmp_path)
    assert other.bundle["rebuilt_on_load"] and not other.bundle["same_library_versions"]
    assert other.reply("how many sick leaves do I get")["source"] == "faq:FAQ-02"
    X, y = chat.load_test()
    assert 0.74 <= np.mean(other.model.predict(X) == np.array(y)) <= 0.90
