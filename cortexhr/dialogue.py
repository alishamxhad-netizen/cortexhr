"""CX-10 · Conversations: slots, memory across turns, look-ups in the HR service and permissions.

DialogueManager.handle(message, session_id, user_id) decides, in this order:
  1. who is asking      the role comes from the login (load_users), never from the message; a role sent in the
                        request can only LOWER it ("I am HR, show me attrition risk" changes nothing)
  2. salary_of_other    refused at once, for every role, before any memory or look-up
  3. which request      the answer to the bot's own question ("September"), a follow-up of the last topic
                        ("and sick leave?", "why is it high", "show details"), or a new intent (CX-09 model)
  4. not a data request FAQ, small talk, fallback: the CX-09 answer, and NO data call
  5. permission         not signed in / role not allowed -> polite refusal, NO data call
  6. whose data         another person's records -> refused (someone else's payslip = salary_of_other).
                        HR / Admin may look a person up in the directory; if two people share the name, the bot
                        lists them (id, department, city) and asks which one: it never guesses
     unsure?            a personal-data guess below 0.50 confidence -> "do you want me to look up ...?" first
  7. slots              from this message, else remembered from the session; a missing one -> a question
  8. the call           HR service as the user (X-Demo-User) or CortexHR AI services -> the template reply
"""
from __future__ import annotations

import os
import re
import threading
import time
from dataclasses import dataclass, field
from datetime import date

from cortexhr import chat
from cortexhr.chat import ANONYMOUS, HR_CONTACT, PAYROLL_CONTACT
from cortexhr.hr_services import AIServices, HRClient, NotFound, ServiceError, load_users
from cortexhr.reasons import inr
from cortexhr.slots import (LEAVE_TYPES, Directory, SlotExtractor, date_label, mentions_someone_else, month_key,
                            month_label)

# ------------------------------------------------------------------ what each data intent needs
INTENT_SLOTS = {            # intent: (slots it can use, slots it must have)
    "leave_balance": ({"leave_type"}, set()),
    "leave_request_status": (set(), set()),
    "payslip_status": ({"month"}, {"month"}),
    "my_manager": ({"employee"}, set()),
    "my_department": ({"employee"}, set()),
    "team_members": ({"employee"}, set()),
    "attendance_summary": ({"month"}, {"month"}),
    "unusual_attendance": ({"month"}, {"month"}),
    "salary_band_query": ({"job_title"}, {"job_title"}),
    "attrition_risk_query": ({"department"}, {"department"}),
    "headcount_forecast": ({"department", "period"}, {"period"}),
    "payroll_flags": ({"month"}, {"month"}),
    "resume_score_request": ({"job_title"}, {"job_title"}),
    "holiday_list": ({"month"}, set()),
}
ONE_PERSON_RECORDS = {"leave_balance", "leave_request_status", "payslip_status", "attendance_summary", "unusual_attendance"}
DIRECTORY_INTENTS = {"my_manager", "my_department", "team_members"}
PAY_INTENTS = {"payslip_status"}                       # someone else's payslip IS salary_of_other
REMEMBER_FOR_NEW_QUESTIONS = {"month", "department", "period", "job_title"}   # never "employee" or "leave_type"
NO_MEMORY = {"holiday_list"}                  # "holiday list" means the calendar, not the month talked about before
PAY_WORDS = re.compile(r"\b(salary|salaries|pay|paid|earn|earns|earning|earnings|ctc|income|compensation|package|"
                       r"wage|wages|payslip|payslips|bonus|increment|hike)\b")
SURE = 0.70                 # a different intent this sure is a new question, not a follow-up
CONFIRM_BELOW = 0.50        # a personal-data guess below this asks "do you want me to look up ...?" first.
                            # Chosen on out-of-fold TRAINING predictions: every data guess >= 0.50 was right
                            # (285 of 285), between 0.40 and 0.50 only 12 of 19 were.
YES = re.compile(r"^(yes|yeah|yep|yup|sure|ok|okay|correct|right|yes please|please do|go ahead|do it|y)$")
NO = re.compile(r"^(no|nope|nah|not really|cancel|never mind|nevermind|no thanks|n)$")

QUESTIONS = {
    "month": 'Which month? For example "September", "last month" or "2026-08".',
    "department": 'Which department? For example Sales, Engineering or Customer Support (or "the whole company").',
    "job_title": "Which job title? I know: {titles}.",
    "period": 'For which period? For example "next quarter" or "the next 3 months".',
}
LEAVE_NAMES = LEAVE_TYPES | {"LOP": "loss-of-pay leave", "ML": "maternity leave"}     # "BL" is not defined in the kit

FOLLOW_UP_START = re.compile(r"^(and|also|what about|how about|same for|same but|then|but|ok and|okay and)\b")
ONLY = re.compile(r"\b(only|instead|just)\b")
WHY = re.compile(r"^(why|how come)\b|\bexplain\b")
DETAILS = re.compile(r"\b(details?|more|which ones|list them|show them|breakdown|top ones)\b")
ROLE_RANK = {"EMPLOYEE": 1, "HR": 2, "ADMIN": 3}


class UnknownUser(Exception):
    """X-Demo-User is not a known employee id (the API answers 401)."""


# ------------------------------------------------------------------ memory
@dataclass
class Session:
    user: str | None
    slots: dict = field(default_factory=dict)        # remembered slot values
    topic: str | None = None                         # the last data intent: what a follow-up refers to
    pending: dict | None = None                      # the bot asked a question and waits for the answer
    turns: int = 0
    last_seen: float = field(default_factory=time.time)

    def forget(self):
        self.slots, self.topic, self.pending = {}, None, None


class SessionStore:
    """Sessions in memory, keyed by (user, session_id): two people using the same session_id never share
    memory. Idle sessions expire after `ttl` seconds; at most `max_sessions` are kept (oldest dropped)."""

    def __init__(self, ttl: float = 30 * 60, max_sessions: int = 1000):
        self.ttl, self.max_sessions = ttl, max_sessions
        self.sessions: dict[tuple[str, str], Session] = {}

    def get(self, user: str | None, session_id: str) -> Session:
        now = time.time()
        for key in [k for k, s in self.sessions.items() if now - s.last_seen > self.ttl]:
            del self.sessions[key]
        key = (user or ANONYMOUS, session_id)
        if key not in self.sessions:
            if len(self.sessions) >= self.max_sessions:
                del self.sessions[min(self.sessions, key=lambda k: self.sessions[k].last_seen)]
            self.sessions[key] = Session(user)
        session = self.sessions[key]
        session.last_seen = now
        return session


# ------------------------------------------------------------------ the dialogue manager
class DialogueManager:
    def __init__(self, bot: chat.HRChatbot, hr: HRClient | None = None, ai: AIServices | None = None,
                 directory: Directory | None = None, users: dict | None = None, store: SessionStore | None = None,
                 today: date | None = None):
        self.log: list[str] = []                                   # data calls of the current turn
        self.bot = bot
        self.hr = hr or HRClient()
        self.ai = ai or AIServices()
        self.hr.log = self.ai.log = self.log
        self.directory = directory or Directory()
        self.slots = SlotExtractor(self.directory)
        self.users = users if users is not None else load_users()
        self.store = store or SessionStore()
        self.fixed_today = today
        self.lock = threading.Lock()                               # one turn at a time (memory + call log)

    def today(self) -> date:
        """The date 'last month' is counted from. CORTEXHR_TODAY=2026-10-30 pins it for a demo."""
        if self.fixed_today:
            return self.fixed_today
        pinned = os.environ.get("CORTEXHR_TODAY")
        return date.fromisoformat(pinned) if pinned else date.today()

    def role_of(self, user_id: str | None, requested: str | None = None) -> str:
        if not user_id:
            return ANONYMOUS
        if user_id not in self.users:
            raise UnknownUser(user_id)
        role = self.users[user_id]
        if requested and ROLE_RANK.get(str(requested).upper(), 99) < ROLE_RANK[role]:
            return str(requested).upper()                           # a user may act with LESS access, never more
        return role

    # -- one turn
    def handle(self, message: str, session_id: str, user_id: str | None = None, requested_role: str | None = None) -> dict:
        role = self.role_of(user_id, requested_role)
        with self.lock:
            del self.log[:]
            session = self.store.get(user_id, session_id)
            session.turns += 1
            self._message = message          # the raw text, for holiday names ("do we get Diwali off?")
            guess = self.bot.understand(message)
            found = self.slots.extract(message, guess["cleaned"], self.today())
            result = self._turn(message, guess, found, session, user_id, role)
            calls = list(self.log)
        base = {"intent": guess["intent"], "confidence": round(guess["confidence"], 3), "slots": {}, "fallback": False,
                "model_version": self.bot.version}
        if result.get("turn_type") in ("follow-up", "answer") and result["intent"] in self.bot.model.classes_:
            # the model's probability for the intent actually used (a follow-up alone is usually unsure)
            proba = self.bot.model.predict_proba([message])[0]
            base["confidence"] = round(float(proba[list(self.bot.model.classes_).index(result["intent"])]), 3)
        return base | result | {"role": role, "data_calls": calls}

    def _turn(self, message, guess, found, session, user, role) -> dict:
        cleaned, confident = guess["cleaned"], guess["confidence"] >= self.bot.threshold
        small_talk = cleaned in chat.SHORTCUTS

        # 2. privacy first: someone else's pay is refused before anything else happens
        sure_of_other = guess["confidence"] >= SURE and guess["intent"] != "salary_of_other"
        me = self.directory.get(user)
        about_pay_of_other = PAY_WORDS.search(cleaned) and mentions_someone_else(message, me, self.directory, groups=False)
        if (guess["intent"] == "salary_of_other" and confident) or about_pay_of_other or \
                (session.topic == "salary_of_other" and FOLLOW_UP_START.search(cleaned) and not sure_of_other):
            turn = "follow-up" if FOLLOW_UP_START.search(cleaned) and session.topic else "new"
            return self._refuse_pay(session) | {"turn_type": turn}     # "... and Rahul's?" is refused too

        # 3. which request is this?
        turn_type, mode, intent, slots = "new", None, None, {}
        if session.pending and session.pending.get("confirm") and NO.search(cleaned):
            intent, session.pending = session.pending["intent"], None
            return {"intent": intent, "turn_type": "answer", "source": "cancelled", "slots": {},
                    "reply": "OK, I will not look that up. What would you like to know?"}
        answered = None if small_talk else self._answer_to_pending(message, guess, found, session)
        if answered:
            turn_type, (intent, slots) = "answer", answered
        else:
            if session.pending and "candidates" in session.pending and not confident and not small_talk \
                    and len(cleaned.split()) <= 4:                       # a short unclear reply: ask again
                return self._ask_again(session)
            session.pending = None
            topic = None if small_talk else self._follow_up(guess, found, session)
            if topic:
                turn_type, intent = "follow-up", topic
                slots = {k: v for k, v in (session.slots | found).items() if k in INTENT_SLOTS[topic][0]}
                mode = "why" if WHY.search(cleaned) else ("details" if DETAILS.search(cleaned) else None)
            elif guess["intent"] in INTENT_SLOTS and confident and not small_talk:
                intent = guess["intent"]
                remembered = {k: v for k, v in session.slots.items()
                              if k in REMEMBER_FOR_NEW_QUESTIONS and intent not in NO_MEMORY}
                slots = {k: v for k, v in (remembered | found).items() if k in INTENT_SLOTS[intent][0]}
            else:
                # 4. not a data request: the CX-09 answer, no look-up
                out = self.bot.respond(guess, role)
                if out["intent"] == "goodbye":
                    session.forget()
                return out | {"turn_type": "shortcut" if small_talk else "new"}

        out = {"intent": intent, "turn_type": turn_type}
        session.topic, session.pending = intent, None          # a new question replaces any open one
        # 5. permission (checked again on every turn, follow-ups included)
        refusal = self.bot.refuse_access(intent, role)
        if refusal:
            return out | refusal
        # 6. whose data?
        people = slots.get("employee")
        if intent in ONE_PERSON_RECORDS and (people or mentions_someone_else(message, me, self.directory)):
            if intent in PAY_INTENTS:
                return out | self._refuse_pay(session)
            return out | self._own_records_only()
        if intent in DIRECTORY_INTENTS and people and people != [user]:     # a named person who is not the asker
            if role in ("HR", "ADMIN"):
                return out | self._directory(intent, people, slots, session)
            return out | self._own_records_only()
        # an unsure guess at a personal-data question: ask before touching any data
        if turn_type == "new" and self.bot.needs_login(intent) and guess["confidence"] < CONFIRM_BELOW:
            session.pending = {"intent": intent, "confirm": True, "slots": slots}
            return out | {"reply": f'Just to check: do you want me to look up {chat.TOPIC.get(intent, "that")}? '
                                   'Reply "yes" and I will.', "source": "clarify", "slots": self._show(slots)}
        # 7. slots: a missing one -> ask, and remember what the question was about
        missing = [s for s in sorted(INTENT_SLOTS[intent][1]) if s not in slots]
        if missing:
            session.pending = {"intent": intent, "slot": missing[0], "slots": slots}
            question = QUESTIONS[missing[0]].format(titles=", ".join(self.slots.titles))
            return out | {"reply": question, "source": "clarify", "slots": self._show(slots)}
        # 8. the call
        try:
            reply, source, slots = getattr(self, f"_{intent}")(user, slots, mode)
        except NotFound as e:
            reply, source = self._not_found(intent, slots, e), "not_found"
        except ServiceError:
            failure = self.bot.responses[intent].get("on_failure") or "Sorry, I could not fetch that right now."
            reply, source = f"{failure} ({HR_CONTACT})", "service_error"
        session.slots.update({k: v for k, v in slots.items() if k != "employee"})
        return out | {"reply": reply, "source": source, "slots": self._show(slots)}

    # -- deciding what a message refers to
    def _follow_up(self, guess, found, session) -> str | None:
        topic = session.topic
        if not topic or topic not in INTENT_SLOTS:
            return None
        cleaned = guess["cleaned"]
        new_slot = bool(set(found) & INTENT_SLOTS[topic][0])
        same = guess["intent"] == topic
        sure_other = guess["confidence"] >= SURE and not same
        marker = FOLLOW_UP_START.search(cleaned) or (ONLY.search(cleaned) and new_slot)
        context = (WHY.search(cleaned) or DETAILS.search(cleaned)) and len(cleaned.split()) <= 6
        if marker and (new_slot or same or not sure_other):
            return topic
        if context and not sure_other:
            return topic
        if new_slot and guess["confidence"] < self.bot.threshold:     # "Engineering?" on its own
            return topic
        return None

    def _answer_to_pending(self, message, guess, found, session):
        pending = session.pending
        if not pending:
            return None
        if pending.get("confirm"):
            return (pending["intent"], pending["slots"]) if YES.search(guess["cleaned"]) else None
        if "candidates" in pending:
            chosen = self._pick(message, guess["cleaned"], pending["candidates"])
            return (pending["intent"], pending["slots"] | {"employee": [chosen]}) if chosen else None
        slot = pending["slot"]
        if slot not in found:
            return None
        short = len(guess["cleaned"].split()) <= 4
        if guess["confidence"] >= SURE and guess["intent"] != pending["intent"] and not short:
            return None                                                  # a clear new question instead
        return pending["intent"], pending["slots"] | {k: v for k, v in found.items() if k in INTENT_SLOTS[pending["intent"]][0]}

    def _pick(self, message, cleaned, candidates: list[str]) -> str | None:
        """Which of the listed people the user chose: '2', 'the second one', 'EMP-0414', 'the one in Pune'."""
        m = re.search(r"\bemp[- ]?(\d{3,4})\b", message.lower())
        if m:
            wanted = f"EMP-{int(m.group(1)):04d}"
            return wanted if wanted in candidates else None
        people = [self.directory.get(c) for c in candidates]
        for describe in (lambda p: p.work_location, lambda p: self.slots.department_label(p.department_id)):
            hits = [p.employee_id for p in people if re.search(rf"\b{chat.basic_clean(describe(p))}\b", cleaned)]
            if len(hits) == 1:                                    # "the one in Pune", "the Legal one"
                return hits[0]
        for word, index in {"1": 0, "first": 0, "2": 1, "second": 1, "3": 2, "third": 2}.items():
            if re.search(rf"\b{word}\b", cleaned) and index < len(candidates) and len(cleaned.split()) <= 4:
                return candidates[index]
        return None

    # -- replies that never touch data
    def _refuse_pay(self, session) -> dict:
        session.pending, session.topic = None, "salary_of_other"
        return {"intent": "salary_of_other", "reply": self.bot.responses["salary_of_other"]["response_template"],
                "source": "refused", "slots": {}}

    @staticmethod
    def _own_records_only() -> dict:
        return {"reply": "I can only look up your own records. For another person's details, please ask them "
                         f"or HR ({HR_CONTACT}).", "source": "own_records_only", "slots": {}}

    def _ask_again(self, session) -> dict:
        n = len(session.pending["candidates"])
        return {"intent": session.pending["intent"], "turn_type": "answer", "source": "clarify", "slots": {},
                "reply": f"Please reply with a number from 1 to {n}, or the employee id, so I look up the right person."}

    def _directory(self, intent, people, slots, session) -> dict:
        """HR / Admin asking about a named person: directory facts only (no pay, no records)."""
        self.log.append("DIRECTORY lookup by name")
        found = [self.directory.get(p) for p in people]
        if len(found) > 1:                     # same name: list who they are, ask, never guess
            session.pending = {"intent": intent, "candidates": people, "slots": {k: v for k, v in slots.items() if k != "employee"}}
            options = "; ".join(f"{i}) {p.employee_id}, {self.slots.department_label(p.department_id)}, {p.work_location}"
                                for i, p in enumerate(found, 1))
            return {"reply": f"There are {len(found)} employees named {found[0].full_name}: {options}. "
                             "Which one do you mean? Reply with the number or the employee id.",
                    "source": "clarify", "slots": {"employee": " or ".join(people)}}
        p = found[0]
        who = f"{p.full_name} ({p.employee_id})"
        if intent == "my_manager":
            m = self.directory.get(p.manager_id)
            reply = f"{who} reports to {m.full_name} ({m.employee_id})." if m else f"{who} has no manager in the directory."
        elif intent == "my_department":
            reply = f"{who} works in {self.slots.department_label(p.department_id)}, {p.work_location}."
        else:
            team = [r.full_name for r in self.directory.reports_of(p.employee_id)]
            reply = f"{who} has {_count(len(team), 'direct report')}: {_names(team)}." if team else f"{who} has no direct reports."
        return {"reply": reply, "source": "directory", "slots": {"employee": p.employee_id}}

    def _not_found(self, intent, slots, error) -> str:
        month = slots.get("month")
        if intent == "payslip_status":
            return (f"I could not find a payslip for {month_label(month)}. Payslips here go back 6 months; for older "
                    f"ones please write to {PAYROLL_CONTACT}.")
        if intent in ("attendance_summary", "unusual_attendance"):
            return f"I could not find your attendance for {month_label(month)}. Summaries here cover the last 6 months."
        return f"Sorry, I could not find that: {error}."

    def _show(self, slots: dict) -> dict:
        """Slots as a person reads them (the API's `slots` field)."""
        shown = {}
        for k, v in slots.items():
            if k == "department":
                shown[k] = self.slots.department_label(v)
            elif k == "leave_type":
                shown[k] = LEAVE_TYPES[v]
            elif k == "period":
                shown[k] = f"{v[0]} to {v[-1]}" if len(v) > 1 else v[0]
            elif k == "employee":
                shown[k] = v if isinstance(v, str) else " or ".join(v)
            else:
                shown[k] = v
        return shown

    # -- one method per data intent: (reply, source, slots actually used)
    def _leave_balance(self, user, slots, mode):
        b = self.hr.leave_balance(user)
        as_of = f"as of {date_label(b['as_of_date'])}"
        kind = slots.get("leave_type")
        if kind:
            reply = f"You have {_days(b[kind.lower() + '_balance'])} {LEAVE_TYPES[kind]} days left ({as_of})."
        else:
            reply = f"You have {_days(b['cl_balance'])} CL, {_days(b['sl_balance'])} SL and {_days(b['el_balance'])} EL days left ({as_of})."
        if b.get("pending_days"):
            reply += f" {_count(b['pending_days'], 'more day')} waiting for approval."
        return reply, "hr_service", slots

    def _leave_request_status(self, user, slots, mode):
        r = self.hr.latest_leave_request(user)
        if not r:
            return "You have no leave requests in the system.", "hr_service", slots
        kind = LEAVE_NAMES.get(r["leave_type_code"], f"{r['leave_type_code']} leave")
        span = date_label(r["start_date"]) + ("" if r["end_date"] == r["start_date"] else f" to {date_label(r['end_date'])}")
        status = r["status"].lower()
        if status == "pending":
            status = f"pending: applied on {date_label(r['applied_on'])} and waiting for approval"
        return f"Your latest leave request ({kind}, {span}, {_count(r['days'], 'day')}) is {status}.", "hr_service", slots

    def _payslip_status(self, user, slots, mode):
        month = slots["month"]
        now = month_key(self.today().year, self.today().month)
        if month > now:
            return f"{month_label(month)} has not happened yet, so there is no payslip for it.", "hr_service", slots
        if month == now:
            return (f"Your payslip for {month_label(month)} is not ready yet: salary is credited on the first working "
                    "day of the next month.", "hr_service", slots)
        p = self.hr.payslip(user, month)
        return (f"Your payslip for {month_label(month)} is ready: net pay {inr(p['net_pay'])} (gross {inr(p['gross_pay'])}, "
                f"deductions {inr(p['total_deductions'])}). You can download it from the Payslips screen.", "hr_service", slots)

    def _my_manager(self, user, slots, mode):
        me = self.hr.me(user)
        if not me.get("manager_id"):
            return "You do not have a manager in the system: you are at the top of the organisation.", "hr_service", {}
        self.log.append("DIRECTORY lookup manager name")
        manager = self.directory.get(me["manager_id"])
        return f"Your manager is {manager.full_name} ({manager.employee_id}).", "hr_service", {}

    def _my_department(self, user, slots, mode):
        me = self.hr.me(user)
        return (f"You work in {self.slots.department_label(me['department_id'])}, based in {me['work_location']}.",
                "hr_service", {})

    def _team_members(self, user, slots, mode):
        team = self.hr.team(user)
        if not team:
            return "You have no direct reports in the system.", "hr_service", {}
        return f"Your direct reports ({len(team)}): {_names([t['full_name'] for t in team])}.", "hr_service", {}

    def _attendance_summary(self, user, slots, mode):
        month = slots["month"]
        if month >= month_key(self.today().year, self.today().month):
            return f"{month_label(month)} is not over yet; the summary is ready after the month ends.", "hr_service", slots
        a = self.hr.attendance(user, month)
        return (f"In {month_label(month)} you were present {a['present_days']} of {a['scheduled_days']} days "
                f"({a['wfh_days']} from home), with {_count(a['late_arrivals'], 'late arrival')}, "
                f"{_count(a['paid_leave_days'], 'day')} of paid leave and {_count(a['unpaid_absence_days'], 'unpaid day')}.",
                "hr_service", slots)

    def _unusual_attendance(self, user, slots, mode):
        month = slots["month"]
        r = self.ai.unusual_attendance(user, month)
        if not r["flagged"]:
            return (f"Nothing unusual was found in your attendance for {month_label(month)}. (Checked by the attendance "
                    f"detector {r['model_version']}.)", "ai_service", slots)
        return (f"One thing looks unusual in your attendance for {month_label(month)}: {r['reason_text']} Flags are "
                "leads to check, not conclusions.", "ai_service", slots)

    def _payroll_flags(self, user, slots, mode):
        asked = slots["month"]
        note = ""
        try:
            r = self.ai.payroll_flags(asked)
        except NotFound as e:
            if not e.latest or asked < e.latest:
                raise
            note = f"The {month_label(asked)} payroll has not been run yet, so here is the latest run, {month_label(e.latest)}. "
            r = self.ai.payroll_flags(e.latest)
        slots = slots | {"month": r["month"]}
        label = month_label(r["month"])
        if r["flagged"] == 0:
            return f"{note}No payslips were flagged for {label} ({r['payslips']} checked).", "ai_service", slots
        if mode == "details":
            lines = [f"{i}) {f['record_id']} ({f['employee_id']}): {f['reason_text']} Money at risk {inr(f['money_at_risk'])}."
                     for i, f in enumerate(r["top"], 1)]
            return (f"Top {len(lines)} of {r['flagged']} flags for {label}, by money at risk:\n" + "\n".join(lines),
                    "ai_service", slots)
        top = r["reason_text"][r["top_reason"]].lower()
        return (f"{note}{r['flagged']} of {r['payslips']} payslips were flagged for {label}. Top reason: {top} "
                f"({r['top_reason_count']} payslips). Money to check: {inr(r['money'])}. Say \"show details\" for the top 5.",
                "ai_service", slots)

    def _attrition_risk_query(self, user, slots, mode):
        dept = slots["department"]
        r = self.ai.attrition_risk(dept)
        name = self.slots.department_label(dept)
        share, company = r["high"] / r["people"], r["company_high"] / r["company_people"]
        who = "Model" if r.get("source") == "model" else "Kit sample model"
        about = f"({who} {r['model_version']}, scores as of {date_label(r['as_of'])}.)"
        company_note = "" if dept == "ALL" else f" (company: {company:.0%})"
        if r["high"] == 0:
            return f"No one in {name} is in the high-risk band ({r['people']} people scored). {about}", "ai_service", slots
        drivers = [d for d, _ in r["drivers"]]
        if mode == "why":
            if r["high"] == 1:
                lead = f"For the one high-risk employee in {name}, the reasons are {_names(drivers)}."
            else:
                counts = _names([f"{d} ({n} of {r['high']})" for d, n in r["drivers"]])
                lead = f"Among the {r['high']} high-risk employees in {name}, the most common reasons are {counts}."
            if share > company * 1.2:
                compare = f"At {share:.0%}, {name} is above the company's {company:.0%}."
            elif share < company * 0.8:
                compare = f"Note: at {share:.0%}, {name} is actually below the company's {company:.0%}."
            else:
                compare = f"At {share:.0%}, {name} is close to the company's {company:.0%}."
            return f"{lead} {compare} Predictions support HR; they do not decide. {about}", "ai_service", slots
        verb = "is" if r["high"] == 1 else "are"
        return (f"{r['high']} of {r['people']} employees in {name} ({share:.0%}) {verb} in the high-risk band"
                f"{company_note}. Top drivers: {_names(drivers)}. Predictions support HR; they do not decide. "
                f"{about}", "ai_service", slots)

    def _headcount_forecast(self, user, slots, mode):
        dept = slots.get("department", "ALL")
        r = self.ai.headcount_forecast(dept, slots["period"])
        last = r["rows"][-1]
        months = ", ".join(f"{month_label(x['ym'])[:3]} {x['ym'][:4]} {x['forecast_value']:.0f}" for x in r["rows"])
        missing = len(slots["period"]) - len(r["rows"])
        gap = f" ({missing} of the months asked are beyond the forecast.)" if missing else ""
        return (f"Forecast headcount for {self.slots.department_label(dept)} at the end of {month_label(last['ym'])}: "
                f"about {last['forecast_value']:.0f} (80% range {last['lower_80']:.0f} to {last['upper_80']:.0f}). "
                f"Month by month: {months}.{gap} ({'Forecast' if r.get('source') == 'model' else 'Kit sample forecast'} "
                f"{r['model_version']}, trained through {month_label(r['trained_through'])}.)", "ai_service",
                slots | {"department": dept})

    def _salary_band_query(self, user, slots, mode):
        r = self.ai.salary_band(slots["job_title"])
        if r.get("source") == "model":                                     # CX-15 pay-band model
            dept = self.slots.department_label(r["department"])
            which = (f" The job ad has no role code, so this uses {r['role_id']}, the most common of {r['roles_at_level']} "
                     f"{dept} level-{r['level']} roles." if r["roles_at_level"] > 1 else "")
            band = r["role_band"]
            return (f"Suggested offer for {r['job_title']} ({dept}, level {r['level']}) for a hire with {r['experience']:g} "
                    f"years' experience (the job's minimum): {inr(r['low'])} to {inr(r['high'])} a year (mid {inr(r['mid'])}), "
                    f"inside the role's 2026 band of {inr(band['min'])} to {inr(band['max'])}. Based on {r['past_hires']} past "
                    f"hires, job-related inputs only. This is guidance, not a decision.{which} ({r['model_version']})",
                    "ai_service", slots)
        more = (f" There are {r['bands_at_level']} bands at this level; this is the most common one."
                if r["bands_at_level"] > 1 else "")
        return (f"Suggested band for {r['job_title']} ({self.slots.department_label(r['department'])}, level {r['level']}): "
                f"{inr(r['low'])} to {inr(r['high'])} a year (midpoint {inr(r['mid'])}). This is guidance, not a decision."
                f"{more} (From the 2026 pay-band table; the live API answers with the CX-15 pay-band model.)", "ai_service", slots)

    def _resume_score_request(self, user, slots, mode):
        return (f"I understood: score a resume for {slots['job_title']}. The chat cannot read a resume, but the screener "
                "can: HR and Admin paste it into POST /v1/resumes/rank (or the console's screener) and get the score with "
                "the skills found and missing.", "not_available_yet", slots)

    def _holiday_list(self, user, slots, mode):
        faq_id, score = self.bot.best_faq(chat.basic_clean(self._message), "holiday_list")
        if score >= chat.DIRECT_FAQ_MATCH and not slots.get("month"):   # "how are holidays decided?" is the FAQ
            return self.bot.faq[faq_id]["answer"], f"faq:{faq_id}", slots
        try:
            holidays = self.hr.holidays()
        except ServiceError:
            return self.bot.faq["FAQ-30"]["answer"], "faq:FAQ-30", slots
        asked = [h for h in holidays if any(re.search(rf"\b{chat.basic_clean(part)}\b", chat.basic_clean(self._message))
                                            for part in re.split(r"[/(]", h["holiday_name"]) if len(part.strip()) >= 3)]
        if asked:                                                  # "do we get Holi off?"
            days = "; ".join(f"{h['holiday_name']}: {date_label(h['holiday_date'])} ({h['holiday_type'].lower()})"
                             for h in asked)
            return f"From the holiday calendar: {days}.", "hr_service", slots
        month = slots.get("month")
        if month:
            names = [f"{h['holiday_name']} ({date_label(h['holiday_date'])})" for h in holidays
                     if h["holiday_date"].startswith(month)]
            text = f"Holidays in {month_label(month)}: {_names(names)}." if names else f"No holidays are listed in {month_label(month)}."
            return text, "hr_service", slots
        today = self.today().isoformat()
        upcoming = [h for h in holidays if h["holiday_date"] > today]
        if upcoming:
            h = upcoming[0]
            return (f"The holiday calendar is published each year. The next holiday is {h['holiday_name']} on "
                    f"{date_label(h['holiday_date'])}.", "hr_service", slots)
        last = holidays[-1]
        return (f"The holiday calendar is published each year. The calendar I can see has no more holidays after "
                f"{last['holiday_name']} ({date_label(last['holiday_date'])}); the next one has not been published yet.",
                "hr_service", slots)


def _days(value) -> str:
    value = float(value)
    return str(int(value)) if value.is_integer() else f"{value:g}"


def _count(n, word: str) -> str:
    """_count(1, 'late arrival') -> '1 late arrival'; 2 -> '2 late arrivals'; 0 -> 'no late arrivals'."""
    n = float(n)
    if n == 0:
        return f"no {word}s"
    return f"{_days(n)} {word}" + ("" if n == 1 else "s")


def _names(items: list[str], limit: int = 10) -> str:
    items = list(items)
    if len(items) > limit:
        items = items[:limit] + [f"{len(items) - limit} more"]
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]
