"""The CortexHR Insights Console (CX-19): one tab per feature, every answer from the live API, every answer labelled.

People at risk is the first tab and opens already filled in: it is what an HR manager looks at first.
Each handler below calls the API through `api()`, turns the answer into a card (views.py) and, if anything goes wrong,
returns a friendly message instead of crashing. The console keeps no data about people: the API is the only source.
"""
import json
import logging
import re
import uuid
from pathlib import Path

import gradio as gr
from fastapi import FastAPI

from . import CONSOLE_VERSION
from . import views as v
from .api import CortexAPI, FriendlyError

log = logging.getLogger("cortexhr.console")

EXAMPLES = Path(__file__).resolve().parent / "examples"
RECORDS = json.loads((EXAMPLES / "records.json").read_text(encoding="utf-8"))
RESUMES = json.loads((EXAMPLES / "resumes.json").read_text(encoding="utf-8"))
JOBS = json.loads((EXAMPLES / "jobs.json").read_text(encoding="utf-8"))
PAYROLL_RUN = EXAMPLES / "payroll_run_2026_02.json"
ROLES: dict = {}                     # role_id -> the API's role row, filled when the page connects

# Demo sign-in: the API trusts the X-Demo-User header, so anyone can choose any of these. Real use needs real sign-in.
USERS = [("HR manager (Hemant Mathew)", "EMP-0011"),
         ("Employee (Sasi Shetty)", "EMP-0188"),
         ("Admin (Sanjay Kumar)", "EMP-0099")]
QUESTIONS = ["How many casual leaves do I have left?", "Show my payslip for September",
             "What is the leave policy?", "How much does my colleague earn?",
             "Who is at risk of leaving in Sales?", "What is the salary band for a data analyst?"]
BANDS = [("High", "High"), ("Medium", "Medium"), ("Low", "Low"), ("Everyone", "All")]
DEPARTMENT_CHOICES = [("All departments", "ALL")] + [(name, d) for d, name in v.DEPARTMENTS.items()]
FORECAST_DEPARTMENTS = [("Whole company", "ALL")] + [(name, d) for d, name in v.DEPARTMENTS.items()]
METRIC_CHOICES = [(name, key) for key, (name, _unit) in v.METRICS.items()]
UNEXPECTED = "Something unexpected went wrong in the console. Please try again; if it keeps happening, tell the CortexHR team."
SEPARATOR = re.compile(r"^\s*-{3,}\s*$", re.M)        # resumes are separated by a line of three dashes

_api: CortexAPI | None = None


def api() -> CortexAPI:
    """The API client, made on first use from CORTEXHR_API_URL."""
    global _api
    if _api is None:
        _api = CortexAPI()
    return _api


def use_api(client: CortexAPI | None) -> None:
    """Point the console at another API (the tests use the real API app in the same process); None = start again from
    CORTEXHR_API_URL on the next call."""
    global _api
    _api = client


def answer(make, on_error=lambda card: card):
    """Run `make()`. If it fails, return a friendly card instead (`on_error` places it among the handler's outputs)."""
    try:
        return make()
    except FriendlyError as e:
        card = v.problem(e.message, e.problems)
    except Exception:                                  # a bug or an answer we did not expect: never show a traceback
        log.exception("console handler failed")
        card = v.problem(UNEXPECTED)
    return on_error(card)


# ------------------------------------------------------------------ at page load
def connect():
    """Wake the API, show its version and the models' health, and fill the role list. Runs when the page opens."""
    try:
        health, monitoring = api().get("/v1/health"), api().get("/v1/monitoring")
        roles = {r["role_id"]: r for r in api().get("/v1/pay/roles")}
        status, models = v.status_line(health, monitoring), v.models_in_use(health, monitoring, api().base_url)
        ROLES.clear()
        ROLES.update(roles)
        first = "R002" if "R002" in roles else next(iter(roles), None)
        return status, models, gr.Dropdown(choices=[v.role_choice(r) for r in roles.values()], value=first)
    except FriendlyError as e:
        message = e.message
    except Exception:                                  # an answer we did not expect: say so, never crash
        log.exception("connect failed")
        message = UNEXPECTED
    return f"🔴 **Not connected to the AI service.** {message}", v.problem(message), gr.Dropdown(choices=[], value=None)


# ------------------------------------------------------------------ people at risk
def show_people(user, band, dept, limit):
    params = {"limit": int(limit)}
    if band and band != "All":
        params["band"] = band
    if dept and dept != "ALL":
        params["department_id"] = dept
    return answer(lambda: v.risk_list(api().get("/v1/attrition/risk", params=params, user=user),
                                      params.get("band"), params.get("department_id")))


def employee_id(text: str) -> str:
    """'emp 298', '298' or 'EMP-0298' -> 'EMP-0298' (anything else is returned as typed, upper case)."""
    t = re.sub(r"\s+", "", text or "").upper()
    if t.isdigit():
        return f"EMP-{int(t):04d}"
    m = re.fullmatch(r"EMP-?(\d{1,4})", t)
    return f"EMP-{int(m.group(1)):04d}" if m else t


def look_up(user, text):
    emp = employee_id(text)
    if not re.fullmatch(r"EMP-\d{4}", emp):
        return v.problem("Type an employee id like EMP-0298 (or just 298).")
    return answer(lambda: v.one_person(api().get(f"/v1/attrition/risk/{emp}", user=user)))


# ------------------------------------------------------------------ payroll and attendance checks
def pick_case(key):
    case = RECORDS[key]
    return v.record_summary(case), json.dumps(case["record"], indent=2)


def check_one(key, edited):
    try:
        record = json.loads(edited) if (edited or "").strip() else RECORDS[key]["record"]
    except json.JSONDecodeError as e:
        return v.problem(f"The record is not valid JSON (line {e.lineno}, column {e.colno}: {e.msg}). "
                         "Choose the example again to start over.")
    if not isinstance(record, dict):
        return v.problem("The record must be one JSON object, between { and }.")
    path = "/v1/anomaly/payroll" if "payroll_item_id" in record else "/v1/anomaly/attendance"
    return answer(lambda: v.check_result(api().post(path, record)))


def check_run():
    rows = json.loads(PAYROLL_RUN.read_text(encoding="utf-8"))["rows"]
    return answer(lambda: v.run_result(api().post("/v1/anomaly/payroll/batch", {"rows": rows}), "February 2026 payroll run"))


# ------------------------------------------------------------------ the assistant
def session_id(request: gr.Request | None) -> str:
    """One conversation per open page: the API remembers it (per signed-in person) for 30 minutes."""
    key = getattr(request, "session_hash", None) or uuid.uuid4().hex
    return "console-" + re.sub(r"[^A-Za-z0-9_-]", "", key)[:30]


def ask(message, history, user, request: gr.Request):
    message, history = (message or "").strip(), list(history or [])
    if not message:
        return history, ""
    if len(message) > 500:
        reply = v.problem("Please keep a question under 500 characters.")
    else:
        reply = answer(lambda: v.chat_reply(api().post("/v1/chat", {"message": message, "session_id": session_id(request)},
                                                       user=user)))
    return history + [{"role": "user", "content": message}, {"role": "assistant", "content": reply}], ""


def new_conversation():
    return [], ""


# ------------------------------------------------------------------ the resume screener
def show_job(job_id):
    job = JOBS.get(job_id)
    return v.job_summary(job) if job else ""


def example_resumes(job_id):
    return "\n\n---\n\n".join(r["resume_text"].strip() for r in RESUMES.get(job_id, []))


def split_resumes(text: str) -> list[str]:
    return [part.strip() for part in SEPARATOR.split(text or "") if part.strip()]


def rank(user, job_id, text):
    resumes = split_resumes(text)
    if not job_id:
        return v.problem("Choose a job first.")
    if not resumes:
        return v.problem("Paste at least one resume, or press “Load 6 example resumes”.")
    if len(resumes) > 50:
        return v.problem(f"That is {len(resumes)} resumes; the screener ranks up to 50 at a time.")
    short = next((i for i, r in enumerate(resumes, 1) if len(r) < 30), None)
    if short:
        return v.problem(f"Resume {short} is too short to score: it needs at least 30 characters.")
    body = {"job_id": job_id, "resumes": [{"resume_id": f"R{i}", "resume_text": r[:20_000]} for i, r in enumerate(resumes, 1)]}
    return answer(lambda: v.ranking(api().post("/v1/resumes/rank", body, user=user)))


# ------------------------------------------------------------------ the forecast
def show_forecast(dept, metric):
    if dept != "ALL" and metric != "headcount_end":
        return "", v.problem("Exits, hires and the attrition rate are forecast for the whole company only. "
                             "Choose “Whole company”, or “Headcount at month end” for a department.")

    def make():
        data = api().get("/v1/forecast", params={"department_id": dept, "metric": metric})
        return v.forecast_chart(data), v.forecast_table(data)
    return answer(make, lambda card: ("", card))      # no chart; the message goes where the table would be


# ------------------------------------------------------------------ pay bands
def show_band(role_id, years):
    if not role_id:
        return v.problem("Choose a role first (the list fills in when the page connects to the AI service).")
    if years is None or not 0 <= float(years) <= 45:
        return v.problem("Years of experience must be between 0 and 45.")
    body = {"role_id": role_id, "prior_experience_years": float(years)}
    return answer(lambda: v.pay_band(api().post("/v1/pay/band", body), ROLES.get(role_id)))


# ------------------------------------------------------------------ the page
INTRO = """# CortexHR Insights Console
AI help for Zenith Nova's HR team. **Every answer is AI-generated, for human review:** a person checks it before
anything is decided. *Fictional training data.* On a phone, the **•••** button next to the tab shows all 7 tabs."""

CSS = """
.gradio-container {max-width: 1000px !important; margin: auto !important}
footer {display: none !important}
.prose ol {padding-left: 2.4em !important}
/* 7 tabs must not widen the page on a phone: let the tab row shrink, then Gradio moves what does not fit under ••• */
.tab-wrapper {min-width: 0 !important; height: auto !important}
.tab-container {flex-wrap: wrap !important; height: auto !important; min-width: 0 !important; overflow: visible !important}
"""


def tab_note(text: str) -> gr.Markdown:
    return gr.Markdown(text, elem_classes="tab-note")


def build() -> gr.Blocks:
    with gr.Blocks(title="CortexHR Insights Console", analytics_enabled=False) as demo:
        gr.Markdown(INTRO)
        user = gr.Radio(USERS, value="EMP-0011", label="You are (demo sign-in)",
                        info="Anyone can choose anyone here; real HR data would need a real sign-in.")
        status = gr.Markdown("⏳ **Connecting to the AI service…** It sleeps when nobody uses it, so the first answer "
                             "can take about a minute.")

        with gr.Tabs(selected="people"):
            with gr.Tab("People at risk", id="people"):
                tab_note("**Start here.** Who might leave in the next 12 months, and what raised each score. "
                         "For HR managers: the High band is where a conversation helps most.")
                with gr.Row():
                    band = gr.Radio(BANDS, value="High", label="Risk band", min_width=220)
                    dept = gr.Dropdown(DEPARTMENT_CHOICES, value="ALL", label="Department", min_width=200)
                    limit = gr.Slider(5, 100, value=10, step=5, label="How many people", min_width=200)
                show = gr.Button("Show people", variant="primary")
                people = gr.Markdown("⏳ Loading the High band…")
                with gr.Accordion("Look up one employee", open=False):
                    emp = gr.Textbox(label="Employee id", placeholder="EMP-0298 (or just 298)", max_lines=1)
                    find = gr.Button("Look up")
                    person = gr.Markdown()
                with gr.Accordion("How to read these scores (limits)", open=False):
                    gr.Markdown(v.LIMITS["people"])

            with gr.Tab("Payroll checks", id="anomalies"):
                tab_note("Find payslips and attendance months that look wrong **before** they cost money. "
                         "For payroll and HR operations.")
                run = gr.Button("Check February 2026's payroll run (418 payslips)", variant="primary")
                run_out = gr.Markdown()
                gr.Markdown("**Or check one record:**")
                case = gr.Dropdown([(c["label"], k) for k, c in RECORDS.items()], value="payslip_decimal", label="Example")
                case_info = gr.Markdown(v.record_summary(RECORDS["payslip_decimal"]))
                with gr.Accordion("Change the numbers (advanced: the record the console sends)", open=False):
                    record = gr.Code(json.dumps(RECORDS["payslip_decimal"]["record"], indent=2), language="json", label="Record")
                check = gr.Button("Check this record", variant="primary")
                check_out = gr.Markdown()
                with gr.Accordion("How to read these checks (limits)", open=False):
                    gr.Markdown(v.LIMITS["anomalies"])

            with gr.Tab("HR assistant", id="assistant"):
                tab_note("Ask HR questions in plain English: leave, payslips, policies, holidays. The answers use the "
                         "records of the person chosen under **You are**; someone else's pay is never shared.")
                chat = gr.Chatbot(label="HR assistant", height=420, feedback_options=None, buttons=["copy"],
                                  watermark=f"({v.REVIEW})", placeholder="Ask a question below, or pick an example.")
                with gr.Row():
                    msg = gr.Textbox(placeholder="Type a question, e.g. How many casual leaves do I have left?",
                                     show_label=False, max_lines=2, scale=5, min_width=200)
                    send = gr.Button("Send", variant="primary", scale=1, min_width=80)
                gr.Examples(QUESTIONS, inputs=[msg], label="Examples (click one, then Send)")
                clear = gr.Button("Start a new conversation")
                with gr.Accordion("What the assistant can and cannot do (limits)", open=False):
                    gr.Markdown(v.LIMITS["assistant"])

            with gr.Tab("Resume screener", id="screener"):
                tab_note("Rank resumes for one job, with the evidence behind each score. For recruiters (HR or Admin "
                         "sign-in). Names, contact details, city, employers and college are masked before scoring.")
                job = gr.Dropdown([(f"{j['job_title']} ({jid})", jid) for jid, j in JOBS.items()], value="J03", label="Job")
                job_info = gr.Markdown(show_job("J03"))
                texts = gr.Textbox(lines=10, max_lines=20, label="Resumes (separate them with a line of three dashes: ---)",
                                   placeholder="Paste resumes here, or press “Load 6 example resumes”.")
                with gr.Row():
                    load = gr.Button("Load 6 example resumes")
                    go = gr.Button("Rank resumes", variant="primary")
                ranked = gr.Markdown()
                with gr.Accordion("How the score works (limits)", open=False):
                    gr.Markdown(v.LIMITS["screener"])

            with gr.Tab("Forecast", id="forecast"):
                tab_note("How many people Zenith Nova will have over the next 6 months, with an 80% range. "
                         "For workforce planning.")
                with gr.Row():
                    fc_dept = gr.Dropdown(FORECAST_DEPARTMENTS, value="ALL", label="Who", min_width=200)
                    fc_metric = gr.Radio(METRIC_CHOICES, value="headcount_end", label="What", min_width=260)
                chart = gr.HTML()
                table = gr.Markdown()
                with gr.Accordion("How to read the forecast (limits)", open=False):
                    gr.Markdown(v.LIMITS["forecast"])

            with gr.Tab("Pay bands", id="pay"):
                tab_note("A fair offer range for a role and experience, inside the role's 2026 band. For hiring "
                         "managers. Gender, age and career gaps are never used.")
                with gr.Row():
                    role = gr.Dropdown([], label="Role (fills in when the page connects)", min_width=280)
                    years = gr.Number(4, minimum=0, maximum=45, label="Years of experience", min_width=140)
                get_band = gr.Button("Get an offer range", variant="primary")
                band_out = gr.Markdown()
                with gr.Accordion("How the range is made (limits)", open=False):
                    gr.Markdown(v.LIMITS["pay"])

            with gr.Tab("Help", id="help"):
                gr.Markdown(v.HELP)
                models = gr.Markdown("⏳ Connecting…")
                gr.Markdown(f"<sub>{CONSOLE_VERSION}</sub>")

        # what happens when the page opens: connect, then fill the first tab and the forecast
        (demo.load(connect, None, [status, models, role])
             .then(show_people, [user, band, dept, limit], people)
             .then(show_forecast, [fc_dept, fc_metric], [chart, table]))

        user.change(show_people, [user, band, dept, limit], people).then(new_conversation, None, [chat, msg])
        limit.release(show_people, [user, band, dept, limit], people)
        show.click(show_people, [user, band, dept, limit], people)
        band.change(show_people, [user, band, dept, limit], people)
        dept.change(show_people, [user, band, dept, limit], people)
        find.click(look_up, [user, emp], person)
        emp.submit(look_up, [user, emp], person)

        run.click(check_run, None, run_out)
        case.change(pick_case, case, [case_info, record])
        check.click(check_one, [case, record], check_out)

        send.click(ask, [msg, chat, user], [chat, msg])
        msg.submit(ask, [msg, chat, user], [chat, msg])
        clear.click(new_conversation, None, [chat, msg])

        job.change(show_job, job, job_info)
        load.click(example_resumes, job, texts)
        go.click(rank, [user, job, texts], ranked)

        fc_dept.change(show_forecast, [fc_dept, fc_metric], [chart, table])
        fc_metric.change(show_forecast, [fc_dept, fc_metric], [chart, table])

        get_band.click(show_band, [role, years], band_out)
    return demo


def create_app() -> FastAPI:
    """The console as a web app: Gradio at /, plus /healthz for the host's health check."""
    web = FastAPI(title="CortexHR Insights Console", docs_url=None, redoc_url=None, openapi_url=None)

    @web.get("/healthz")
    def healthz():
        return {"status": "ok", "console": CONSOLE_VERSION, "api": api().base_url}

    demo = build().queue(default_concurrency_limit=4)
    return gr.mount_gradio_app(web, demo, path="/", footer_links=[], run_history=False, ssr_mode=False,
                               show_error=False, theme=gr.themes.Soft(), css=CSS)


app = create_app()
