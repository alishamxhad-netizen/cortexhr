"""How the console shows the API's answers: plain cards, Indian rupees, a small chart, and the review label on every
AI output. Plain functions (no Gradio), so tests can check exactly what a person will read."""
from __future__ import annotations

import html
from datetime import date

REVIEW = "AI-generated, for human review"
LABEL = f"🔎 **{REVIEW}.**"                    # starts every AI output in the console (tests check each one)

DEPARTMENTS = {                                # the API sends ids; names come from GET /v1/pay/roles when it answers
    "D01": "Engineering", "D02": "Product & Design", "D03": "Data & AI", "D04": "Sales", "D05": "Marketing",
    "D06": "Customer Support", "D07": "Human Resources", "D08": "Finance & Accounts", "D09": "Operations & IT",
    "D10": "Legal & Compliance",
}
SOURCES = {                                    # where a chat answer came from, in words
    "hr_service": "HR records", "ai_service": "CortexHR models", "directory": "staff directory",
    "policy_summary": "HR policy", "template": "standard reply", "refused": "refused to protect privacy",
    "clarify": "needs one more detail", "fallback": "not sure", "chit_chat": "small talk",
}
METRICS = {                                    # forecast metric -> (what a person sees, unit)
    "headcount_end": ("Headcount at month end", "people"),
    "exits": ("Exits (people leaving)", "people"),
    "hires": ("Hires", "people"),
    "attrition_rate_monthly_pct": ("Monthly attrition rate", "%"),
}


def inr(amount: float) -> str:
    """Rupees with Indian grouping, written like the API's own sentences: 509293 -> 'Rs 5,09,293'."""
    sign, n = ("-" if amount < 0 else ""), int(round(abs(amount)))
    s = str(n)
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        s = ",".join(([head] if head else []) + groups) + "," + tail
    return f"{sign}Rs {s}"


def month(iso: str) -> str:
    """'2026-10-01' -> 'Oct 2026'."""
    d = date.fromisoformat(iso[:10])
    return d.strftime("%b %Y")


def department(dept_id: str, names: dict | None = None) -> str:
    return (names or DEPARTMENTS).get(dept_id, dept_id)


def problem(message: str, problems: list | None = None) -> str:
    """A friendly error card (not an AI output, so no review label)."""
    lines = [f"⚠️ **Couldn't get an answer.** {message}"]
    for p in (problems or [])[:8]:
        field = str(p.get("field", "")).replace("rows.", "row ").replace("_", " ")
        lines.append(f"- **{field}**: {p.get('problem', '')}" + (f" (you sent: {p['you_sent']})" if "you_sent" in p else ""))
    return "\n".join(lines)


# ------------------------------------------------------------------ people at risk
def item(i: int | None, head: str, details: list[str]) -> str:
    """A numbered item with its details indented under it (as far as the number goes, so item 10 works too)."""
    marker = f"{i}. " if i else ""
    pad = " " * max(len(marker), 2)
    return marker + head + "".join(f"\n{pad}- {d}" for d in details if d)


def risk_card(i: int | None, row: dict, names: dict | None = None) -> str:
    score = round(row["risk_score_12m"] * 100)
    head = f"**{row['employee_id']}** · {department(row['department_id'], names)} · **{score}%** · {row['risk_band']} band"
    return item(i, head, [row.get(f"top_reason_{k}") for k in (1, 2, 3)])


def risk_list(data: dict, band: str | None, dept: str | None, names: dict | None = None) -> str:
    rows = data["rows"]
    where = f"in {department(dept, names)}" if dept else "in all departments"
    group = f"in the **{band}** band" if band else "in all bands"
    if not rows:
        return f"{LABEL}\n\nNobody {group} {where} in the {data['as_of']} batch."
    note = rows[0]["model_note"]
    out = [LABEL + " " + note, "",
           f"**{data['matching']} people** {group} {where} · showing the {data['returned']} with the highest scores · "
           f"model {data['model_version']}, data as of {data['as_of']}", ""]
    out += [risk_card(i, r, names) for i, r in enumerate(rows, 1)]
    return "\n".join(out)


def one_person(row: dict, names: dict | None = None) -> str:
    return "\n".join([f"{LABEL} {row['model_note']}", "", risk_card(None, row, names), "",
                      f"<sub>{row['prediction_id']} · model {row['model_version']} · data as of {row['as_of_date']}</sub>"])


# ------------------------------------------------------------------ payroll and attendance checks
def record_summary(case: dict) -> str:
    r, kind = case["record"], case["kind"]
    if kind == "payroll":
        facts = [f"Employee **{r['employee_id']}**, {month(r['month'])}", f"fixed monthly pay {inr(r['monthly_fixed_gross'])}",
                 f"paid for {r['payable_days']:g} days", f"gross pay {inr(r['gross_pay'])}",
                 f"deductions {inr(r['total_deductions'])}", f"net pay {inr(r['net_pay'])}"]
        if r.get("overtime_hours_paid"):
            facts.append(f"overtime {r['overtime_hours_paid']:g} h = {inr(r['overtime_pay'])}")
        if r.get("variable_pay"):
            facts.append(f"{(r.get('variable_pay_type') or 'variable pay').lower()} {inr(r['variable_pay'])}")
        return f"**{case['label']}** (payslip {r['payroll_item_id']}): " + "; ".join(facts) + "."
    facts = [f"Employee **{r['employee_id']}**, {month(r['month'])}", f"{r['present_days']} of {r['scheduled_days']} days present",
             f"{r['avg_hours_worked']:g} hours a day on average", f"{r.get('overtime_hours', 0):g} h overtime",
             f"{r.get('late_arrivals', 0)} late arrivals", f"{r.get('unpaid_absence_days', 0)} unpaid absence days"]
    return f"**{case['label']}** (record {r['attendance_feature_id']}): " + "; ".join(facts) + "."


def check_result(res: dict) -> str:
    flagged = res["flagged"] == "Y"
    what = "payslip" if res["source_dataset"].startswith("payroll") else "attendance month"
    head = f"🚩 **Flagged for review:** {res['reason_text']}" if flagged else f"✅ **Nothing unusual found.** {res['reason_text']}"
    facts = [f"{what} {res['record_id']} of {res['employee_id']}, {month(res['period'])}",
             f"unusualness {res['anomaly_score']:.2f} of 1" + (" (a rule was broken)" if res["anomaly_score"] >= 1 else "")]
    if flagged and res.get("money_at_risk"):
        facts.insert(0, f"money at risk **{inr(res['money_at_risk'])}**")
    return "\n".join([f"{LABEL} A payroll clerk checks every flag before anything is changed.", "", head, "",
                      " · ".join(facts) + f" · model {res['model_version']}"])


def run_result(data: dict, title: str) -> str:
    out = [f"{LABEL} A payroll clerk checks every flag before the run is paid.", "",
           f"**{title}: {data['rows_scored']} payslips checked, {data['rows_flagged']} flagged, "
           f"{inr(data['money_at_risk_total'])} at risk.** Biggest amounts first:", ""]
    for i, r in enumerate(data["results"], 1):
        money = f" · **{inr(r['money_at_risk'])}**" if r.get("money_at_risk") else ""
        out.append(f"{i}. {r['employee_id']} · payslip {r['record_id']}{money} — {r['reason_text']}")
    out += ["", f"<sub>model {data['model_version']} · checked {data['scored_at']}</sub>"]
    return "\n".join(out)


# ------------------------------------------------------------------ the assistant
def chat_reply(answer: dict) -> str:
    sure = round(answer["confidence"] * 100)
    source = answer["source"]
    where = "HR policy" if source.startswith("faq:") else SOURCES.get(source, source.replace("_", " "))
    topic = answer["intent"].replace("_", " ")
    if answer.get("fallback"):
        meaning = "not sure what you meant"
    elif answer.get("turn_type", "new") != "new":            # "and sick leave?": the topic comes from the last question
        meaning = f"a follow-up on \"{topic}\""
    else:
        meaning = f"understood as \"{topic}\" ({sure}% sure)"
    return f"{answer['reply']}\n\n*{REVIEW} · {meaning} · from: {where}*"


# ------------------------------------------------------------------ the resume screener
def job_summary(job: dict) -> str:
    return (f"**{job['job_title']}** ({job['job_id']}, {department(job['department_id'])}, level {job['job_level']}) · "
            f"must-have: {', '.join(job['required_skills'])} · nice to have: {', '.join(job['nice_to_have_skills'])} · "
            f"asks for {job['min_experience_years']}+ years (shown, never scored)")


def without_label(note: str) -> str:
    """The API's notes often start with the same words as the console's label: say them once."""
    rest = note.removeprefix(REVIEW).lstrip(":.; ")
    return rest[:1].upper() + rest[1:]


def ranking(data: dict) -> str:
    out = [f"{LABEL} {without_label(data['note'])}", "",
           f"**{data['job_title']} ({data['job_id']}): {len(data['ranked'])} resumes ranked, best first** · "
           f"R1 is the first resume in the box, R2 the second, and so on · model {data['model_version']}", ""]
    for r in data["ranked"]:
        years = "years not found" if r["years_found"] is None else f"{r['years_found']:g} years"
        missing = ", ".join(r["required_missing"]) or "none"
        head = (f"**{r['resume_id']}** · **{r['score']:.0f} / 100** (must-have {r['points_required']:.0f}/50 · "
                f"nice to have {r['points_nice']:.0f}/20 · wording {r['points_text']:.0f}/30)")
        out.append(item(r["rank"], head, [
            f"must-have found: {', '.join(r['required_found']) or 'none'} · missing: {missing}",
            f"nice to have found: {', '.join(r['nice_found']) or 'none'} · {years} (job asks {r['min_years']})",
            r["explanation"]]))
    return "\n".join(out)


# ------------------------------------------------------------------ the forecast
def number(v: float) -> str:
    """442.8 -> '442.8', 438.0 -> '438' (the ranges are whole people)."""
    return f"{v:,.0f}" if float(v).is_integer() else f"{v:,.1f}"


def forecast_table(data: dict) -> str:
    name, unit = METRICS.get(data["metric"], (data["metric"], ""))
    fmt = (lambda v: f"{v:.2f}%") if unit == "%" else number
    out = [f"{LABEL} {without_label(data['note'])}", "", "| Month | Forecast | 80% range |", "|---|---:|---|"]
    out += [f"| {month(r['forecast_month'])} | **{fmt(r['forecast_value'])}** | {fmt(r['lower_80'])} to {fmt(r['upper_80'])} |"
            for r in data["rows"]]
    out += ["", f"<sub>{name}, {'the whole company' if data['department_id'] == 'ALL' else department(data['department_id'])} · "
                f"model {data['model_version']}, trained on months up to {data['trained_through']} · {data['method']}</sub>"]
    return "\n".join(out)


def forecast_chart(data: dict, names: dict | None = None) -> str:
    """The forecast as a small SVG: the 80% range as a shaded band, the forecast as a line. No chart library."""
    rows = data["rows"]
    name, unit = METRICS.get(data["metric"], (data["metric"], ""))
    who = "the whole company" if data["department_id"] == "ALL" else department(data["department_id"], names)
    lo, hi = min(r["lower_80"] for r in rows), max(r["upper_80"] for r in rows)
    pad = (hi - lo) * 0.15 or 1.0
    lo, hi = lo - pad, hi + pad
    w, h, left, right, top, bottom = 520, 250, 58, 40, 26, 34
    x = lambda i: left + i * (w - left - right) / max(len(rows) - 1, 1)
    y = lambda v: top + (hi - v) * (h - top - bottom) / (hi - lo)
    fmt = (lambda v: f"{v:.2f}%") if unit == "%" else number
    band = " ".join(f"{x(i):.1f},{y(r['upper_80']):.1f}" for i, r in enumerate(rows))
    band += " " + " ".join(f"{x(i):.1f},{y(r['lower_80']):.1f}" for i, r in reversed(list(enumerate(rows))))
    line = " ".join(f"{x(i):.1f},{y(r['forecast_value']):.1f}" for i, r in enumerate(rows))
    described = "; ".join(f"{month(r['forecast_month'])}: {fmt(r['forecast_value'])} "
                          f"(80% range {fmt(r['lower_80'])} to {fmt(r['upper_80'])})" for r in rows)
    title = f"{name}, {who}: forecast with an 80% range"
    parts = [f'<p style="margin:0 0 4px;font-weight:600">{html.escape(title)}</p>',     # outside the chart: it wraps on a phone
             f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="{html.escape(title + ". " + described)}" '
             f'style="max-width:{w + 120}px;font-family:inherit">',
             f'<title>{html.escape(title)}</title>',
             f'<polygon points="{band}" fill="#3b82f6" fill-opacity="0.18" stroke="none"/>',
             f'<polyline points="{line}" fill="none" stroke="#2563eb" stroke-width="2.5"/>']
    for i, r in enumerate(rows):
        parts.append(f'<circle cx="{x(i):.1f}" cy="{y(r["forecast_value"]):.1f}" r="4" fill="#2563eb"/>')
        parts.append(f'<text x="{x(i):.1f}" y="{y(r["forecast_value"]) - 10:.1f}" font-size="14" text-anchor="middle" '
                     f'fill="currentColor">{fmt(r["forecast_value"])}</text>')
        parts.append(f'<text x="{x(i):.1f}" y="{h - 10}" font-size="13" text-anchor="middle" fill="currentColor" '
                     f'opacity="0.8">{month(r["forecast_month"])}</text>')
    for v in (hi - pad, lo + pad):                       # the top and bottom of the 80% range
        parts.append(f'<text x="{left - 8}" y="{y(v) + 4:.1f}" font-size="13" text-anchor="end" fill="currentColor" '
                     f'opacity="0.7">{fmt(v)}</text>')
    parts.append("</svg>")
    caption = (f'<p style="margin:6px 0 0;font-size:13px">🔎 <b>{REVIEW}.</b> Shaded: the range the real number should '
               f'fall in 8 times out of 10. Line: the forecast.</p>')
    return "".join(parts) + caption


# ------------------------------------------------------------------ pay bands
def role_choice(role: dict) -> tuple[str, str]:
    return (f"{role['department']} · level {role['job_level']} · {role['role_id']} "
            f"(band {inr(role['band_min_2026'])} to {inr(role['band_max_2026'])})", role["role_id"])


def pay_band(data: dict, role: dict | None = None) -> str:
    where = f"{role['department']} · level {data['job_level']} · " if role else f"level {data['job_level']} · "
    band = data["role_band_2026"]
    return "\n".join([
        f"{LABEL} {data['note']}", "",
        f"**Recommended offer: {inr(data['low'])} to {inr(data['high'])} a year** (middle {inr(data['mid'])})",
        "",
        f"For {where}{data['role_id']} with {data['prior_experience_years']:g} years' experience. "
        f"The role's 2026 band is {inr(band['min'])} to {inr(band['max'])} (middle {inr(band['mid'])}); "
        f"the advice rests on {data['based_on_past_hires_in_role']} past hires in this role · model {data['model_version']}.",
    ])


# ------------------------------------------------------------------ status, help and limits
HEALTH = {"OK": "🟢", "WATCH": "🟡", "ALERT": "🔴"}


def status_line(health: dict, monitoring: dict) -> str:
    m = monitoring
    return (f"🟢 **Connected** to the CortexHR API {health['api_version']} · model health {HEALTH.get(m['status'], '')} "
            f"**{m['status']}** (drift {m['drift']['status']}, fairness {m['fairness']['status']}; details under Help)")


def models_in_use(health: dict, monitoring: dict, api_url: str) -> str:
    models = health.get("models", {})
    rows = [("People at risk", health.get("attrition", {}).get("model_version")),
            ("Payroll checks: payslips", models.get("payroll", {}).get("model_version")),
            ("Payroll checks: attendance", models.get("attendance", {}).get("model_version")),
            ("HR assistant", health.get("chat", {}).get("model_version")),
            ("Resume screener", health.get("resumes", {}).get("model_version")),
            ("Forecast", health.get("forecast", {}).get("model_version")),
            ("Pay bands", health.get("pay_band", {}).get("model_version"))]
    out = ["### The models behind the answers (live)", "", "| Tab | Model |", "|---|---|"]
    out += [f"| {tab} | `{ver or 'not loaded'}` |" for tab, ver in rows]
    out += ["", f"**Model health {HEALTH.get(monitoring['status'], '')} {monitoring['status']}** "
                f"(monitor `{monitoring['monitor_version']}`, checked {monitoring['checked_at'][:16].replace('T', ' ')} UTC):"]
    out += [f"- {line}" for line in monitoring["summary"]]
    out += ["", f"The console asks the CortexHR API at {api_url} for every answer "
                f"([API documentation]({api_url}/docs) · [the API's own try-it page]({api_url}/) · "
                f"[the monitor's full report]({api_url}/v1/monitoring))."]
    return "\n".join(out)


HELP = """## How to use this console
| Tab | For | What it answers |
|---|---|---|
| **People at risk** (start here) | HR managers | Who might leave in the next 12 months, and what raised each score |
| **Payroll checks** (payslips and attendance) | Payroll, HR operations | Which payslips or attendance months look wrong, and how much money is at risk |
| **HR assistant** | Everyone | Leave, payslips, policies and holidays, in plain English |
| **Resume screener** | Recruiters | A reading order for resumes, with the evidence for each score |
| **Forecast** | Workforce planning | People, hires and exits over the next 6 months, with a range |
| **Pay bands** | Hiring managers | A fair offer range for a role and experience |

**Every answer is AI-generated, for human review.** The models give signals; people decide.

**You are (demo sign-in).** Choose who you are at the top of the page. HR managers and Admins see individual risk
scores and can screen resumes; an employee sees only their own records. This is a demo, so anyone can choose anyone:
real HR data would need a real sign-in.

**If something goes wrong,** a short message says what happened and what to do. The most common one: the free hosting
sleeps after 15 quiet minutes, so the first answer after a break can take about a minute. If the page stops responding
after a long break, reload it.

**Data.** Zenith Nova Technologies and everyone in it are fictional training data.
"""

LIMITS = {
    "people": """- **A score is a signal, not a decision.** 45% means that, in past data, about 45 in 100 people like this one
  left within 12 months. It is an estimate for a group like them, not a prediction about the person.
- **Bands:** High is the top 10% of the 430 people scored on 30 September 2026, Medium the next 20%, Low the rest.
- **The reasons** are what raised the score in the model, not proof of why anyone would leave. Talk to the person;
  never act on the score alone.
- **The model** (`attrition-v2`) learned from 2,389 rows from 2021 to 2025, of which 2,000 are synthetic history. Its
  honest accuracy (ROC-AUC) is about 0.72. The monitor checks its inputs for drift every 6 hours (see Help).
- Individual scores are for HR and Admin only.""",
    "anomalies": """- **A flag means "worth a look", not "wrong".** A payroll clerk checks every flag before anything is changed or paid.
- **Rules** catch definite mistakes (paid twice, negative net pay, a decimal slip): unusualness 1.0. **A model**
  (Isolation Forest) flags unusual combinations, scored from 0 to 1.
- **Money at risk** is the amount the clerk should check. For overtime it is a lower bound.
- The models learned from April 2025 to September 2026. New joiners have little history, and real payroll has arrears
  and adjustments that these fictional payslips do not.""",
    "assistant": """- It understands 33 kinds of HR question, learned from 858 example messages. When it is not sure, it says so
  and points to HR instead of guessing.
- It answers from the records of the person chosen under **You are** (leave, payslips, attendance). HR and Admin can
  also ask about team numbers: risk by department, pay bands, forecasts.
- **It never shares another person's pay,** whoever asks.
- It remembers the conversation for 30 minutes, so follow-ups like "and sick leave?" work. "Start a new conversation"
  forgets it.""",
    "screener": """- **The score (out of 100)** is must-have skills found (50) + nice-to-have skills (20) + how closely the wording
  matches the job ad (30).
- **Years of experience are shown, never scored** (more years would mostly reward age). Names, contact details, city,
  employers and college are masked before scoring.
- Twin resumes that differ only in name, email or college get exactly the same score; the monitor re-checks this every
  6 hours.
- It only sees skills a resume names: someone who describes the work without the skill's name ranks lower. **A
  recruiter reads every resume;** the ranking only sets the reading order. Up to 50 resumes at a time.""",
    "forecast": """- **The 80% range** is where the real number should fall 8 times out of 10. In 25 earlier test windows the company
  headcount fell inside it 90% of the time.
- It assumes **no hiring freeze, hiring drive or pay change** in the next 6 months. March 2027 is the least certain month.
- Departments have their own forecast for headcount only; exits, hires and the attrition rate are for the whole company.
- In those test windows the company headcount forecast was off by about 5 people on average (simple methods: about 10).""",
    "pay": """- **The range comes from past offers** for this role and experience, in 2026 rupees, inside the role's 2026 band.
  About 8 in 10 comparable past offers fall inside it.
- **Job-related inputs only:** gender, age, career gaps and background are never used, and the API refuses them if sent.
- A known penalty in past offers (lower offers after a career gap) is removed. Past offers also show women offered about
  1% less, like for like: that is reported to HR and legal, not corrected yet.
- Advice for the hiring manager and HR, who make the final decision.""",
}
