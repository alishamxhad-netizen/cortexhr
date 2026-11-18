"""CX-11 · Rank resumes against job descriptions, using only job-related evidence.

The score, out of 100 (a recruiter can add it up):
  50  required skills  the share of the job's must-have skills found in the resume (5 skills = 10 points each)
  20  nice-to-have     the share of the job's nice-to-have skills found
  30  text match       TF-IDF cosine between the MASKED resume and the job ad, scaled so the closest
                       resume-job pair seen when the ranker was built = 1. Since CX-12 it counts only words that
                       appear in the job ads, so a hobby, a career-break line or a personal detail cannot move it
                       (job_words_only=False gives the CX-11 version, kept so notebook 11 reproduces)

Never in the score: name, email, city (the resume header), employers, college tier, gender, age, and (since CX-12)
personal-details lines such as 'Date of birth: ...' or 'Religion: ...'. They are removed from the text by
mask_personal() BEFORE anything is counted, and the structured columns that hold them are never read.
Years of experience are extracted and SHOWN (meets the job's minimum or not), but they do not add points:
more years would mostly reward age and penalise career breaks (see the CX-11 report).
"""
from __future__ import annotations

import functools
import re
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from cortexhr.paths import load_sheet

MODEL_VERSION = "resume-rank-1.1"   # 1.1 (CX-12): personal-details lines masked; the wording match counts job-ad words only
WEIGHTS = {"required": 50, "nice": 20, "text": 30}          # points out of 100, fixed BEFORE looking at the labels
NEVER_USED = ["candidate_name", "email", "city", "college_tier", "gender", "age", "date_of_birth", "marital_status",
              "religion", "caste", "nationality", "photo", "current_company"]

# ------------------------------------------------------------------ 1. remove what must never be scored
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[a-z]+)+|[A-Z0-9._%+-]+@[A-Z0-9-]+(?:\.[A-Z]+)+")
TIER = re.compile(r"\btier[\s-]*[123]\b(?:\s+(?:institution|college|university))?", re.IGNORECASE)
# 'ML Engineer, Quantum Leaf Technologies (2.2 yrs)' -> 'ML Engineer, (2.2 yrs)': the employer goes, title and years stay
EMPLOYER = re.compile(r"([,|]\s*)[^,|()\n]+?(\s*\(\d+(?:\.\d+)?\s*yrs?\))", re.IGNORECASE)
# CX-12: 'Gender: Female', 'Date of birth: 12/03/1990', 'Marital status: Married', 'Religion: ...' (a common block in Indian
# resumes; none in the kit's resumes). The label and its value go, up to the end of the line or a two-column gap.
# CX-12: the job ad's 'Location: Bengaluru, Chennai or Hyderabad (hybrid).' is not a skill. Left in, a resume that
# names one of those cities would earn wording points (where a person lives is not job evidence).
AD_LOCATION = re.compile(r"\blocation:[^.\n]*\.?", re.IGNORECASE)
# Only as a label at the start of a line or column, so 'an age-old system' stays.
PERSONAL = re.compile(r"(?:^|(?<=\s\s))[ \t]*(?:date of birth|d\.?o\.?b\.?|age|gender|sex|marital status|religion|caste|"
                      r"nationality|(?:father|mother|husband|wife|spouse)'?s name|photo(?:graph)?)[ \t]*[:-][^\n]*?(?=\s{2,}|$)",
                      re.IGNORECASE | re.MULTILINE)


def header(text: str) -> tuple[str, str]:
    """The name and the city, found by the contact line ('City | email'): the city is before '|' on the
    first line with an email, the name is the line just above it. In a two-column layout the right column
    follows after two or more spaces, so only the left part of each line counts. No email line = no header."""
    lines = [re.split(r"\s{2,}", line.strip())[0] for line in str(text).splitlines() if line.strip()]
    at = next((i for i, line in enumerate(lines) if EMAIL.search(line)), None)
    if at is None:
        return "", ""
    name = lines[at - 1] if at > 0 else ""
    city = lines[at].split("|")[0].strip() if "|" in lines[at] else ""
    return name, city


def mask_personal(text: str) -> str:
    """Remove the name, email, city, employers, college tier and personal-details lines (gender, date of birth,
    marital status, religion, ...), so they cannot reach the score. Works on the text alone (a real resume has no
    structured columns). Employers go too: a famous company is not a skill, and 'Harbor Analytics' would
    otherwise count as the skill 'Analytics'."""
    name, city = header(text)
    out = PERSONAL.sub(" ", EMPLOYER.sub(r"\1\2", EMAIL.sub(" ", str(text))))
    for part in name.split() + ([city] if city else []):
        out = re.sub(rf"\b{re.escape(part)}\b", " ", out, flags=re.IGNORECASE)
    return TIER.sub(" ", out)


def normalise(text: str) -> str:
    """Lowercase; table bars, punctuation and two-column gaps become single spaces ('scikit-learn' -> 'scikit learn')."""
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9+#]+", " ", str(text).lower())).strip()


# ------------------------------------------------------------------ 2. what the resume says: skills and years
SPELLINGS = {"Data Visualization": ["data visualisation"]}        # other ways the same skill is written
SAME_SKILL = {"Excel": {"MS Excel"}, "MS Excel": {"Excel"}}           # a job asking for one accepts the other


def split_skills(cell) -> list[str]:
    return [s.strip() for s in str(cell).split(";") if s.strip() and str(cell) != "nan"]


def find_skills(clean_text: str, vocabulary: list[str]) -> set[str]:
    """Skills named in the (masked, normalised) text: whole words, singular or plural ('REST API' = 'REST APIs').
    Longer skills are matched first and use up their words, so 'Analytics' is not found inside
    'Google Analytics', nor 'Communication' inside 'Customer Communication'."""
    forms = sorted(((form, skill) for skill in vocabulary for form in [normalise(skill)] + SPELLINGS.get(skill, [])),
                   key=lambda pair: -len(pair[0]))
    text, found = f" {clean_text} ", set()
    for form, skill in forms:
        last = form.split()[-1]
        stem = form[:-1] if len(last) >= 4 and last.endswith("s") and not last.endswith("ss") else form   # REST APIs ~ REST API
        pattern = rf"(?<![a-z0-9]){re.escape(stem)}s?(?![a-z0-9])"
        if re.search(pattern, text):
            found.add(skill)
            text = re.sub(pattern, " | ", text)
    return found


def has_skill(found: set[str], skill: str) -> bool:
    return skill in found or bool(SAME_SKILL.get(skill, set()) & found)


def skill_vocabulary(jobs: pd.DataFrame | None = None) -> list[str]:
    """Every skill named by a job description (required or nice-to-have): what a match can be made of."""
    jobs = load_sheet("job_descriptions") if jobs is None else jobs
    return sorted({s for col in ["required_skills", "nice_to_have_skills"] for cell in jobs[col] for s in split_skills(cell)})


def extract_skills(text: str, vocabulary: list[str]) -> list[str]:
    return sorted(find_skills(normalise(mask_personal(text)), vocabulary))


def years_of_experience(text: str) -> float | None:
    """'with 4.8 years of experience' in the summary; else the sum of the '(2.2 yrs)' role durations."""
    m = re.search(r"(\d+(?:\.\d+)?)\s+years? of experience", str(text), flags=re.IGNORECASE)
    if m:
        return float(m.group(1))
    roles = re.findall(r"\((\d+(?:\.\d+)?)\s*yrs?\)", str(text), flags=re.IGNORECASE)
    return round(sum(float(x) for x in roles), 1) if roles else None


# ------------------------------------------------------------------ 3. the score
@dataclass
class ResumeRanker:
    """fit() learns the TF-IDF vocabulary from the masked resumes and the job ads; score() and rank() use it.
    mask=False switches mask_personal() off; it exists only for the CX-12 fairness audit (the "before" version).
    job_words_only=True (CX-12) builds the wording match from the job ads' words only; False = CX-11 (every word)."""
    jobs: pd.DataFrame
    mask: bool = True
    job_words_only: bool = True

    def prepare(self, text) -> str:
        """The text exactly as the screener reads it: masked (unless mask=False) and normalised."""
        return normalise(mask_personal(text) if self.mask else text)

    def fit(self, resume_texts) -> "ResumeRanker":
        self.jobs_ = self.jobs.set_index("job_id")
        self.vocabulary_ = skill_vocabulary(self.jobs)
        masked = [self.prepare(t) for t in resume_texts]
        ads = [normalise(AD_LOCATION.sub(" ", t) if self.job_words_only else t) for t in self.jobs_["description_text"]]
        # CX-12: with job_words_only, words no job ad uses (names, hobbies, 'career break', 'female') are not in the
        # vocabulary, so they cannot dilute the match: only job words move the score
        ad_words = sorted(TfidfVectorizer(stop_words="english").fit(ads).vocabulary_) if self.job_words_only else None
        self.vectorizer_ = TfidfVectorizer(stop_words="english", sublinear_tf=True, vocabulary=ad_words).fit(masked + ads)
        self.ad_vectors_ = self.vectorizer_.transform(ads)
        self.text_scale_ = float(cosine_similarity(self.vectorizer_.transform(masked), self.ad_vectors_).max())
        self._read = functools.lru_cache(maxsize=512)(self._read_text)       # CX-18: see _read_text
        return self

    def _read_text(self, text: str) -> tuple:
        """What the screener reads from one resume, whatever the job: the masked text, the skills found and its word
        vector. Cached for the last 512 resumes since CX-18: the monitor's twin test scores every resume against all
        10 jobs, which read each resume 10 times (3.9 s; cached, the same scores in a fraction of that)."""
        clean = self.prepare(text)
        return clean, frozenset(find_skills(clean, self.vocabulary_)), self.vectorizer_.transform([clean])

    def score(self, text: str, job_id: str) -> dict:
        """One resume against one job: the points, the evidence behind them, and the years (shown, not scored)."""
        job = self.jobs_.loc[job_id]
        clean, found, vector = self._read(text)
        required, nice = split_skills(job["required_skills"]), split_skills(job["nice_to_have_skills"])
        got_req = [s for s in required if has_skill(found, s)]
        got_nice = [s for s in nice if has_skill(found, s)]
        row = list(self.jobs_.index).index(job_id)
        cosine = float(cosine_similarity(vector, self.ad_vectors_[row])[0, 0])
        text_match = min(1.0, cosine / self.text_scale_)
        points = {"required": WEIGHTS["required"] * len(got_req) / len(required),
                  "nice": WEIGHTS["nice"] * len(got_nice) / len(nice) if nice else 0.0,
                  "text": WEIGHTS["text"] * text_match}
        years = years_of_experience(text)
        return {"job_id": job_id, "score": round(sum(points.values()), 1),
                "points_required": round(points["required"], 1), "points_nice": round(points["nice"], 1),
                "points_text": round(points["text"], 1), "text_cosine": round(cosine, 4),
                "required_found": got_req, "required_missing": [s for s in required if s not in got_req],
                "nice_found": got_nice, "years_found": years, "min_years": int(job["min_experience_years"]),
                "meets_min_years": None if years is None else bool(years >= job["min_experience_years"])}

    def rank(self, job_id: str, resumes: pd.DataFrame) -> pd.DataFrame:
        """Score every resume (columns resume_id, resume_text) for one job, best first. Ties keep the input order."""
        rows = [{"resume_id": rid} | self.score(text, job_id) for rid, text in zip(resumes["resume_id"], resumes["resume_text"])]
        ranked = pd.DataFrame(rows).sort_values("score", ascending=False, kind="stable").reset_index(drop=True)
        ranked.insert(0, "rank", np.arange(1, len(ranked) + 1))
        return ranked

    def explain(self, s: dict) -> str:
        """The score in one sentence a recruiter can check."""
        req = f"{len(s['required_found'])} of {len(s['required_found']) + len(s['required_missing'])} must-have skills"
        missing = f" (missing: {', '.join(s['required_missing'])})" if s["required_missing"] else ""
        years = ("experience not stated" if s["years_found"] is None else
                 f"{s['years_found']:g} years, {'meets' if s['meets_min_years'] else 'below'} the {s['min_years']}-year minimum")
        return (f"{s['score']:.0f}/100: {req}{missing} = {s['points_required']:.0f} points; {len(s['nice_found'])} "
                f"nice-to-have = {s['points_nice']:.0f}; wording match = {s['points_text']:.0f}. Not scored: {years}.")


# ------------------------------------------------------------------ 4. how good is the ranking? (vs resume_job_labels)
def ndcg_at_k(relevance_in_our_order, k: int = 5) -> float:
    """Normalised discounted cumulative gain: 1.0 = the top k are the best possible, in the best order."""
    rel = np.asarray(relevance_in_our_order, dtype=float)
    gains = (2 ** rel - 1) / np.log2(np.arange(2, len(rel) + 2))
    ideal = (2 ** np.sort(rel)[::-1] - 1) / np.log2(np.arange(2, len(rel) + 2))
    return float(gains[:k].sum() / ideal[:k].sum()) if ideal[:k].sum() > 0 else 0.0


def evaluate(scores: pd.DataFrame, labels: pd.DataFrame, k: int = 5) -> pd.DataFrame:
    """Per job, on the resumes a human labelled for that job: top-k hits (shortlisted = human score 4-5),
    the most possible, NDCG@k on the 1-5 human score, and Spearman rank agreement with the human score.
    `scores` needs resume_id, job_id, score. Ties are broken by resume_id, never by chance."""
    merged = labels.merge(scores, on=["resume_id", "job_id"], how="left")
    rows = []
    for job_id, g in merged.groupby("job_id", sort=True):
        g = g.sort_values(["score", "resume_id"], ascending=[False, True])
        shortlisted = g["shortlist"].eq("Y")
        rows.append({"job_id": job_id, "labelled": len(g), "shortlisted": int(shortlisted.sum()),
                     f"top{k}_hits": int(shortlisted.head(k).sum()), "possible": int(min(k, shortlisted.sum())),
                     f"ndcg@{k}": round(ndcg_at_k(g["human_suitability_score"] - 1, k), 3),
                     "spearman": round(g["score"].corr(g["human_suitability_score"], method="spearman"), 3)})
    return pd.DataFrame(rows)


def summary(per_job: pd.DataFrame, k: int = 5) -> dict:
    return {f"top{k}_hits": int(per_job[f"top{k}_hits"].sum()), "possible": int(per_job["possible"].sum()),
            f"mean_ndcg@{k}": round(float(per_job[f"ndcg@{k}"].mean()), 3), "mean_spearman": round(float(per_job["spearman"].mean()), 3)}


def score_all(ranker: ResumeRanker, resumes: pd.DataFrame, pairs: pd.DataFrame | None = None) -> pd.DataFrame:
    """Score every (resume, job) pair given (default: every resume against every job)."""
    if pairs is None:
        pairs = pd.MultiIndex.from_product([resumes["resume_id"], ranker.jobs_.index], names=["resume_id", "job_id"]).to_frame(index=False)
    text = resumes.set_index("resume_id")["resume_text"]
    rows = [{"resume_id": r, **ranker.score(text[r], j)} for r, j in zip(pairs["resume_id"], pairs["job_id"])]
    return pd.DataFrame(rows)
