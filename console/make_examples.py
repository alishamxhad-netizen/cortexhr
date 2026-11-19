"""Write the console's example inputs from the kit (run from the repo folder):   python -m console.make_examples

The console ships these small files so it needs no data folder of its own; like all the kit's data they are fictional.
tests/test_console.py checks that the shipped files are exactly what this script writes.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from cortexhr.resumes import split_skills        # the same skill lists the API's GET /v1/resumes/jobs returns

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent / "examples"

# One record per case, from the API's own examples (api_skeleton/examples). Key -> (file, what a person sees in the list)
RECORDS = {
    "payslip_normal": ("payroll_normal", "Payslip: an ordinary month"),
    "payslip_decimal": ("payroll_decimal_slip", "Payslip: gross pay typed with a decimal slip"),
    "payslip_twice": ("payroll_second_payment", "Payslip: the same person and month paid a second time"),
    "attendance_normal": ("attendance_normal", "Attendance: an ordinary month"),
    "attendance_hours": ("attendance_impossible_hours", "Attendance: 19 hours a day for a whole month"),
}
PAYROLL_RUN = "payroll_run_2026_02"          # February 2026's whole run: 418 payslips
TWINS_FROM = "RES-0161"                       # the CX-12 bias-test twins stay out of the examples
SHORTLISTED, OTHERS = 3, 3                    # per job: some strong and some weak resumes, so the ranking means something


def records() -> dict:
    out = {}
    for key, (name, label) in RECORDS.items():
        record = json.loads((ROOT / "api_skeleton" / "examples" / f"{name}.json").read_text(encoding="utf-8"))
        kind = "payroll" if "payroll_item_id" in record else "attendance"
        out[key] = {"label": label, "kind": kind, "record": record}
    return out


def resumes() -> dict:
    """For each job: 3 resumes the kit's reviewers shortlisted and 3 they did not, in resume-id order (the order gives
    nothing away; the labels are never shown)."""
    labels = pd.read_csv(ROOT / "03_Data" / "csv" / "resume_job_labels.csv")
    texts = pd.read_csv(ROOT / "03_Data" / "csv" / "resumes.csv").set_index("resume_id")["resume_text"]
    labels = labels[labels["resume_id"] < TWINS_FROM].sort_values("resume_id")
    out = {}
    for job_id, rows in labels.groupby("job_id"):
        picked = pd.concat([rows[rows["shortlist"] == "Y"].head(SHORTLISTED), rows[rows["shortlist"] == "N"].head(OTHERS)])
        out[job_id] = [{"resume_id": rid, "resume_text": texts[rid]} for rid in sorted(picked["resume_id"])]
    return out


def jobs() -> dict:
    """The 10 job ads, as GET /v1/resumes/jobs returns them, so the screener tab can show a job before the API answers."""
    ads = pd.read_csv(ROOT / "03_Data" / "csv" / "job_descriptions.csv")
    return {j["job_id"]: {"job_id": j["job_id"], "job_title": j["job_title"], "department_id": j["department_id"],
                          "job_level": int(j["job_level"]), "min_experience_years": int(j["min_experience_years"]),
                          "required_skills": split_skills(j["required_skills"]),
                          "nice_to_have_skills": split_skills(j["nice_to_have_skills"])} for _, j in ads.iterrows()}


def write() -> list[Path]:
    OUT.mkdir(exist_ok=True)
    files = {"records.json": records(), "resumes.json": resumes(), "jobs.json": jobs(),
             f"{PAYROLL_RUN}.json": json.loads((ROOT / "api_skeleton" / "examples" / f"{PAYROLL_RUN}.json").read_text(encoding="utf-8"))}
    written = []
    for name, data in files.items():
        path = OUT / name
        compact = name.startswith(PAYROLL_RUN)                # 418 payslips: one line keeps the file small
        text = json.dumps(data, separators=(",", ":"), ensure_ascii=False) if compact else json.dumps(data, indent=1, ensure_ascii=False)
        path.write_text(text + "\n", encoding="utf-8")
        written.append(path)
    return written


if __name__ == "__main__":
    for p in write():
        print(f"wrote {p.relative_to(ROOT)} ({p.stat().st_size:,} bytes)")
