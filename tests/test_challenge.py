"""CX-20 Final Challenge: attrition-v3 = attrition-v2 without overall experience (an age stand-in).
It is saved and documented, but not served: the API's risk list stays on attrition-v2 until a manager decides."""
import inspect
import json

import numpy as np

from cortexhr import attrition as at
from cortexhr import explain
from cortexhr.features import feature_lists
from cortexhr.paths import ROOT, load_sheet


def test_v3_leaves_out_only_the_age_stand_in():
    every = {c for cols in feature_lists().values() for c in cols}
    kept = {c for cols in feature_lists(exclude=at.V3_EXCLUDED).values() for c in cols}
    assert at.V3_EXCLUDED == ("total_experience_years",) and every - kept == {"total_experience_years"}


def test_v3_keeps_v2s_settings_and_ignores_experience():
    v2, v3 = at.load_attrition("attrition-v2"), at.load_attrition("attrition-v3")
    assert v3["params"] == v2["params"] and v3["model_version"] == "attrition-v3"
    gone = set(v2["features"]) - set(v3["features"])
    assert gone and all("total_experience_years" in name for name in gone) and not set(v3["features"]) - set(v2["features"])
    scoring = load_sheet("attrition_scoring_2026")
    scores = at.predict_proba(v3, scoring)
    assert len(scores) == 430 and ((scores > 0) & (scores < 1)).all()
    older = scoring.assign(total_experience_years=scoring["total_experience_years"] + 20)
    assert np.allclose(at.predict_proba(v3, older), scores)             # experience cannot move a v3 score
    assert not np.allclose(at.predict_proba(v2, older), at.predict_proba(v2, scoring))   # but it moves v2's


def test_v3_is_a_challenger_and_the_api_still_serves_v2():
    info = json.loads((ROOT / "models" / "models_info.json").read_text())
    assert info["attrition_v3"]["status"].startswith("challenger")
    assert info["attrition_v3"]["evaluation"]["excluded"] == ["total_experience_years"]
    assert inspect.signature(explain.batch_report).parameters["version"].default == "attrition-v2"


def test_the_challenge_evidence_and_notes_are_there():
    evidence = (ROOT / "reports" / "cx20_challenge_attrition_v3.md").read_text(encoding="utf-8")
    assert "Rule (a)" in evidence and "Rule (b)" in evidence and "## Decision" in evidence
    notes = (ROOT / "docs" / "final_challenge.md").read_text(encoding="utf-8")
    for part in ("## 1. Why this improvement", "## 2. What I decided before running anything", "## 3. What happened",
                 "## 4. The decision", "## 5. What it does not fix"):
        assert part in notes, part
