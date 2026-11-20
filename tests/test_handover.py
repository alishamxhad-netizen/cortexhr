"""CX-20 tests: a model card for every model, the release notes and version, the architecture picture, the re-run of
every evaluation (evaluate_all.py) and the live check (live_check.py). No API is started here: the comparison logic
is tested on small hand-made answers, and the real comparison is run against the live service (reports/)."""
import inspect
import json
import os
import re

import evaluate_all
import live_check
from cortexhr import __version__, attrition, explain, resumes
from cortexhr.paths import ROOT

CARDS = ROOT / "docs" / "model_cards"
PARTS = ["Purpose", "Not for", "Data", "Method", "Metrics", "Explanations", "Fairness", "Limits & risks", "Version & owner"]


def served_versions(challengers: bool = True) -> set[str]:
    """Every model version in models/models_info.json (without the challengers if asked), plus the three the API
    reads from elsewhere."""
    info = json.loads((ROOT / "models" / "models_info.json").read_text())
    found = {entry["model_version"] for entry in info.values() if challengers or not entry.get("status", "").startswith("challenger")}
    found.add(resumes.MODEL_VERSION)
    found |= {json.loads((ROOT / "models" / name).read_text())["model_version"] for name in ("pay_band_v1.json", "forecast_v1.json")}
    found.add(served_attrition())
    return found


def served_attrition() -> str:
    """The attrition version behind the API's risk list: the default of explain.batch_report()."""
    return inspect.signature(explain.batch_report).parameters["version"].default


def cards() -> dict[str, str]:
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(CARDS.glob("*.md")) if p.name != "README.md"}


# ------------------------------------------------------------------ model cards
def test_every_model_has_a_card_with_all_nine_parts():
    versions = served_versions()
    assert versions == {"iforest-attendance-1.0", "iforest-payroll-1.0", "chat-intent-1.0", "attrition-v1",
                        "attrition-v2", "resume-rank-1.1", "pay-band-1.0", "headcount-flow-1.0",
                        "attrition-v3"}                                    # the Final Challenge's challenger
    titles = {name: text.splitlines()[0] for name, text in cards().items()}
    for v in versions:
        owners = [name for name, title in titles.items() if f"`{v}`" in title]
        assert len(owners) == 1, f"{v}: needs exactly one card, found {owners}"
    for name, text in cards().items():
        headings = re.findall(r"^## (.+)$", text, flags=re.M)
        assert headings == PARTS, f"{name}: parts {headings}"
        assert "Owner:** Shamshad Ali" in text and "20 Nov 2026" in text, name


def test_the_card_index_lists_every_card_and_the_model_not_to_release():
    index = (CARDS / "README.md").read_text(encoding="utf-8")
    for name in cards():
        assert f"({name})" in index, name
    assert "would not release yet" in index and "attrition-v2" in index


def test_the_registry_says_what_the_api_serves():
    """The API's risk list, the chat and the monitor use attrition-v2, so the registry must call it the model in use."""
    info = json.loads((ROOT / "models" / "models_info.json").read_text())
    assert served_attrition() == attrition.MODEL_VERSION == "attrition-v2"
    assert info["attrition_v2"]["status"].startswith("in use") and info["attrition_v1"]["status"].startswith("baseline")


# ------------------------------------------------------------------ release notes, version, architecture
def test_release_notes_version_and_changelog_agree():
    notes = (ROOT / "RELEASE_NOTES.md").read_text(encoding="utf-8")
    assert __version__ == "1.0.0" and "v1.0.0" in notes.splitlines()[0]
    for heading in ("## What is included", "## What is not included", "## Known limits"):
        assert heading in notes, heading
    for v in served_versions(challengers=False):                         # a challenger is not part of the release
        assert f"`{v}`" in notes, v
    assert "## [1.0.0]" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")


def test_the_architecture_picture_is_drawn_and_shown():
    source = (ROOT / "docs" / "architecture.mmd").read_text(encoding="utf-8")
    assert source.splitlines()[2].startswith("flowchart") and (ROOT / "docs" / "architecture.png").stat().st_size > 50_000
    assert "docs/architecture.png" in (ROOT / "README.md").read_text(encoding="utf-8")


# ------------------------------------------------------------------ evaluate_all.py
def test_rerun_ignores_line_endings_timings_and_the_time_of_the_run(tmp_path):
    def same(a: str, b: str, name: str) -> bool:
        (tmp_path / f"a{name}").write_bytes(a.encode())
        (tmp_path / f"b{name}").write_bytes(b.encode())
        return evaluate_all.contents(tmp_path / f"a{name}") == evaluate_all.contents(tmp_path / f"b{name}")

    assert same("model,auc,fit_seconds\nLR,0.71,1.0\n", "model,auc,fit_seconds\r\nLR,0.71,2.5\r\n", ".csv")
    assert same("checked 2026-11-18T03:30:18+00:00\n", "checked 2026-11-19T18:29:23+00:00\n", ".md")
    assert not same("model,auc\nLR,0.71\n", "model,auc\nLR,0.72\n", ".csv")          # a real number still counts
    assert not same("High 43\n", "High 44\n", ".md")


def test_rerun_classifies_every_file_a_notebook_wrote(tmp_path, monkeypatch):
    repo, copy = tmp_path / "repo", tmp_path / "copy"
    committed = {"kept.md": "High 43\n", "moved.md": "High 43\n", "untouched.md": "x\n", "cx07_friend_test.md": "| 1 | Y |\n"}
    for root in (repo, copy):
        (root / "reports").mkdir(parents=True)
        for name, text in committed.items():
            (root / "reports" / name).write_text(text)
    monkeypatch.setattr(evaluate_all, "ROOT", repo)
    before = evaluate_all.snapshot(copy)

    def notebook_writes(name: str, text: str) -> None:          # a later modification time, as a notebook run gives
        path = copy / "reports" / name
        path.write_bytes(text.encode())
        later = path.stat().st_mtime_ns + 1_000_000_000
        os.utime(path, ns=(later, later))

    notebook_writes("kept.md", "High 43\r\n")                  # rewritten, same numbers (Windows line ending)
    notebook_writes("moved.md", "High 44\n")                    # rewritten, a number moved
    notebook_writes("extra.md", "new\n")                        # not in the repository
    notebook_writes("cx07_friend_test.md", "| 1 |  |\n")         # the blank form, over the friend's answers
    result = {f["file"]: f["result"] for f in evaluate_all.compare(copy, before, evaluate_all.snapshot(copy))}
    assert result == {"reports/kept.md": "same", "reports/moved.md": "changed", "reports/extra.md": "new",
                      "reports/cx07_friend_test.md": "filled-in"}


def test_the_rerun_evidence_shows_every_notebook_and_no_changed_number():
    text = (ROOT / "reports" / "cx20_evaluation_rerun.md").read_text(encoding="utf-8")
    notebooks = sorted(p.name for p in (ROOT / "notebooks").glob("[0-9]*.ipynb"))
    assert all(f"`{name}`" in text for name in notebooks)
    assert re.search(r"\*\*Result: \d+ files rewritten with the same contents, 0 changed, 0 new", text)
    assert f"{len(notebooks)} of {len(notebooks)} notebooks ran without an error" in text


# ------------------------------------------------------------------ live_check.py
def test_live_check_compares_numbers_with_a_tolerance_and_skips_times():
    same = {"score": 0.4521, "band": "High", "rows": [1, 2], "scored_at": "10:00", "session_id": "a"}
    assert live_check.differences(same, same | {"score": 0.4521000001, "scored_at": "11:00", "session_id": "b"}) == []
    found = live_check.differences(same, same | {"score": 0.46, "band": "Medium", "rows": [1]})
    assert found == [".band: live 'High', repository 'Medium'", ".rows: 2 items live, 1 in the repository",
                     ".score: live 0.4521, repository 0.46"]
    assert live_check.differences({"a": 1}, {"a": 1, "b": 2}) == [".b: only in the repository"]
    assert live_check.differences({"ok": True}, {"ok": 1}) == [".ok: live 'True', repository '1'"]


def test_live_check_runs_the_local_api_with_the_live_settings():
    settings = live_check.live_settings()
    assert settings["CORTEXHR_ENV"] == "production" and settings["CORTEXHR_TODAY"] == "2026-10-30"
    assert settings["CORTEXHR_HR_URL"] == "in-process"


def test_live_check_leaves_out_only_what_changes_per_run():
    model = {"model_version": "m", "trained_at": "t", "trained_on": {}, "loaded_at": "now", "same_library_versions": True}
    health = {"api_version": "1.0.0", "environment": "production", "started_at": "now", "startup_seconds": 9.1,
              "release": {"commit": "abc1234", "python": "3.13.9", "libraries": {"pandas": "3.0.6"}},
              "process": {"memory_mb": 200}, "models": {"payroll": model},
              "chat": {"model_version": "c", "confidence_threshold": 0.4, "trained_on": {}, "same_library_versions": True,
                       "rebuilt_on_load": False, "hr_service": "in-process", "today": "2026-10-30", "open_sessions": 3,
                       "loaded_at": "now"},
              "attrition": {"model_version": "attrition-v2", "as_of": "2026-09-30", "rows": 430, "rebuilt_on_load": False,
                            "loaded_at": "now"},
              "monitoring": {"monitor_version": "monitor-1.0", "status": "WATCH", "checked_at": "now"},
              "resumes": {}, "pay_band": {}, "forecast": {}, "settings": {}, "limits": {}}
    view = json.dumps(live_check.health_view(health))
    for volatile in ("abc1234", "3.13.9", "memory_mb", "startup_seconds", "open_sessions", "now"):
        assert volatile not in view, volatile
    assert "attrition-v2" in view and "WATCH" in view and "3.0.6" in view
