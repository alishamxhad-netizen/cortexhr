"""CX-10 · Slots: the details a request needs, found in the message with simple, testable rules.

  month        "March", "mrach", "last month", "this month", "Sep 2026", "2026-09"   -> "2026-09"
  leave_type   "casual" / "CL", "sick" / "SL", "earned" / "privilege" / "EL"          -> "CL" / "SL" / "EL"
  department   "Sales", "Support", "Engineering", "IT" (capital letters only), "whole company" -> "D04" ... / "ALL"
  job_title    the 10 job titles in job_descriptions ("Data Analyst", "Software Engineer" ...)
  period       "next quarter", "this quarter", "next 3 months", "Q1 2027"  -> a list of months
  employee     full names from the employee directory -> one or MORE employee ids (6 names are shared!)

Relative dates ("last month", "next quarter") are resolved against `today`, which the caller passes in, so the
same message always gives the same answer in tests.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

import pandas as pd

from cortexhr.chat import basic_clean
from cortexhr.paths import ROOT, load_sheet

MOCK_DATA = ROOT / "mock_services" / "mock_data"

# ------------------------------------------------------------------ months
MONTHS = {"january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3, "april": 4, "apr": 4, "may": 5,
          "june": 6, "jun": 6, "july": 7, "jul": 7, "august": 8, "aug": 8, "september": 9, "sept": 9, "sep": 9,
          "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12}
MONTH_WORD = r"\b(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\b(?:\s+(20\d\d))?"
RELATIVE_MONTH = {"this month": 0, "current month": 0, "last month": -1, "previous month": -1, "past month": -1,
                  "month before last": -2, "next month": 1}
# "may" is also a verb ("may I apply for leave"), so it only counts as a month in phrases like these:
MAY_AS_MONTH = re.compile(r"\b(in|for|of|since|until|from|during|last|this|in the month of)\s+may\b"
                          r"|\bmay\s+(20\d\d|payslip|salary|pay|attendance|month)\b")


def shift_month(year: int, month: int, by: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) + by
    return index // 12, index % 12 + 1


def month_key(year: int, month: int) -> str:
    return f"{year:04d}-{month:02d}"


def month_label(key: str) -> str:
    """'2026-09' -> 'September 2026'."""
    year, month = (int(x) for x in key.split("-"))
    return date(year, month, 1).strftime("%B %Y")


def date_label(value) -> str:
    """'2026-03-03' -> '3 March 2026'."""
    d = pd.Timestamp(value)
    return f"{d.day} {d.strftime('%B %Y')}"


def extract_month(raw: str, cleaned: str, today: date) -> str | None:
    """The month a message talks about, as 'YYYY-MM'. A month name without a year means its most recent
    occurrence up to this month ('March' asked in October 2026 = March 2026; 'November' = November 2025)."""
    lower = raw.lower()
    m = re.search(r"\b(20\d\d)[-/](0?[1-9]|1[0-2])\b", lower)                  # 2026-09, 2026/9
    if m:
        return month_key(int(m.group(1)), int(m.group(2)))
    m = re.search(r"\b(0?[1-9]|1[0-2])[-/](20\d\d)\b", lower)                  # 09/2026
    if m:
        return month_key(int(m.group(2)), int(m.group(1)))
    for phrase, by in RELATIVE_MONTH.items():
        if re.search(rf"\b{phrase}\b", cleaned):
            return month_key(*shift_month(today.year, today.month, by))
    for m in re.finditer(MONTH_WORD, cleaned):
        word, year = m.group(1), m.group(2)
        if word == "may" and not MAY_AS_MONTH.search(cleaned):
            continue
        number = MONTHS[word]
        if year:
            return month_key(int(year), number)
        return month_key(today.year if number <= today.month else today.year - 1, number)
    return None


# ------------------------------------------------------------------ forecast period
WORD_NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "twelve": 12}


def extract_period(cleaned: str, today: date) -> list[str] | None:
    """Months a forecast question covers. Quarters are calendar quarters (Q1 = January-March); the reply
    always names the months, so the user can see which ones were used."""
    quarter_start = (today.month - 1) // 3 * 3 + 1
    if re.search(r"\b(next|coming|following) quarter\b", cleaned):
        year, month = shift_month(today.year, quarter_start, 3)
        return [month_key(*shift_month(year, month, i)) for i in range(3)]
    if re.search(r"\b(this|current) quarter\b", cleaned):
        return [month_key(*shift_month(today.year, quarter_start, i)) for i in range(3)]
    m = re.search(r"\bq([1-4])(?:\s+(20\d\d))?\b", cleaned)
    if m:
        year = int(m.group(2)) if m.group(2) else today.year
        start = (int(m.group(1)) - 1) * 3 + 1
        if not m.group(2) and (year, start + 2) < (today.year, today.month):   # Q1 asked in October = next Q1
            year += 1
        return [month_key(year, start + i) for i in range(3)]
    m = re.search(r"\bnext (\d+|" + "|".join(WORD_NUMBERS) + r") months\b", cleaned)
    if m:
        n = int(m.group(1)) if m.group(1).isdigit() else WORD_NUMBERS[m.group(1)]
        return [month_key(*shift_month(today.year, today.month, i)) for i in range(1, min(n, 12) + 1)]
    if re.search(r"\bnext month\b", cleaned):
        return [month_key(*shift_month(today.year, today.month, 1))]
    return None


# ------------------------------------------------------------------ leave types
LEAVE_TYPES = {"CL": "casual leave", "SL": "sick leave", "EL": "earned leave"}
LEAVE_WORDS = [(r"\b(casual|cl)\b", "CL"), (r"\b(sick|sl|medical leave)\b", "SL"),
               (r"\b(earned|el|privilege|pl|annual leave)\b", "EL")]


def extract_leave_type(cleaned: str) -> str | None:
    for pattern, code in LEAVE_WORDS:
        if re.search(pattern, cleaned):
            return code
    return None


# ------------------------------------------------------------------ departments and job titles
def department_names() -> dict[str, str]:
    """D01 -> 'Engineering' ... from monthly_headcount_history (the kit has no separate departments table)."""
    h = load_sheet("monthly_headcount_history")[["department_id", "department_name"]].drop_duplicates()
    return {r.department_id: r.department_name for r in h.itertuples() if r.department_id != "ALL"}


DEPARTMENT_WORDS = [            # (pattern on the cleaned text, department id); checked in this order
    (r"\b(whole company|company wide|companywide|all departments|overall|company total|entire company)\b", "ALL"),
    (r"\bexecutive office\b", "D00"),
    (r"\bengineering\b|\bengineers\b", "D01"),
    (r"\bproduct and design\b|\bproduct\b|\bdesign\b", "D02"),
    (r"\bdata and ai\b|\bdata science\b|\bdata team\b|\bai team\b", "D03"),
    (r"\bsales\b", "D04"),
    (r"\bmarketing\b", "D05"),
    (r"\bcustomer support\b|\bsupport\b", "D06"),
    (r"\bhuman resources\b|\bhr team\b|\bhr department\b", "D07"),
    (r"\bfinance and accounts\b|\bfinance\b|\baccounts\b|\baccounting\b", "D08"),
    (r"\boperations and it\b|\boperations\b|\bops\b", "D09"),
    (r"\blegal and compliance\b|\blegal\b|\bcompliance\b", "D10"),
]
# Words that need the original capital letters, because "it" and "hr" are also ordinary words:
DEPARTMENT_CAPITALS = [(r"\bIT\b", "D09"), (r"\b(?:in|for|of)\s+HR\b", "D07")]


def job_titles() -> list[str]:
    return load_sheet("job_descriptions")["job_title"].tolist()


def extract_job_title(cleaned: str, titles: list[str]) -> str | None:
    """Longest title first, so 'senior software engineer' is not read as 'software engineer'."""
    text = cleaned.replace("machine learning engineer", "ml engineer")
    for title in sorted(titles, key=len, reverse=True):
        if re.search(r"\b" + re.escape(title.lower()) + r"s?\b", text):
            return title
    return None


def extract_department(raw: str, cleaned: str, titles: list[str]) -> str | None:
    text = cleaned
    for title in titles:                                   # "Customer Support Executive" is a job, not Support
        text = re.sub(r"\b" + re.escape(title.lower()) + r"s?\b", " ", text)
    for pattern, dept in DEPARTMENT_WORDS:
        if re.search(pattern, text):
            return dept
    for pattern, dept in DEPARTMENT_CAPITALS:
        if re.search(pattern, raw):
            return dept
    return None


# ------------------------------------------------------------------ employees (the directory)
@dataclass(frozen=True)
class Person:
    employee_id: str
    full_name: str
    department_id: str
    work_location: str
    manager_id: str | None


class Directory:
    """The company phone book: id, name, department, location and manager. No pay, no personal records.
    Built from the mock service's employees.csv (a real system would call a people-search API)."""

    def __init__(self, employees: pd.DataFrame | None = None):
        emp = employees if employees is not None else pd.read_csv(MOCK_DATA / "employees.csv")
        self.people = {r.employee_id: Person(r.employee_id, r.full_name, r.department_id, r.work_location,
                                             r.manager_id if isinstance(r.manager_id, str) else None)
                       for r in emp.itertuples()}
        self.by_name: dict[str, list[str]] = {}
        for p in self.people.values():
            self.by_name.setdefault(basic_clean(p.full_name), []).append(p.employee_id)
        self.longest = max(len(n.split()) for n in self.by_name)

    def get(self, employee_id: str | None) -> Person | None:
        return self.people.get(employee_id) if employee_id else None

    def find(self, text: str) -> tuple[str, list[str]] | None:
        """The first full name in the text and ALL employee ids with that name: ('kiran pandey', [id1, id2])."""
        words = [w.removesuffix("'s") for w in basic_clean(text).split()]
        for size in range(self.longest, 1, -1):
            for i in range(len(words) - size + 1):
                name = " ".join(words[i:i + size])
                if name in self.by_name:
                    return name, self.by_name[name]
        return None

    def reports_of(self, employee_id: str) -> list[Person]:
        return [p for p in self.people.values() if p.manager_id == employee_id]


# Words that point at another person. Used only for questions about ONE person's records
# (leave, payslip, attendance), where "my colleague's attendance" must not return the asker's own.
OTHER_PERSON = re.compile(r"\b(colleague|colleagues|coworker|coworkers|co worker|teammate|teammates|boss|someone|"
                          r"somebody|his|her|him|he|she|their|them|manager's)\b")
OTHER_GROUP = re.compile(r"\b(anyone|everyone|everybody|other employees|other people|all employees)\b")
NOT_A_PERSON = {"it", "that", "what", "who", "where", "there", "here", "let", "today", "yesterday", "tomorrow",
                "month", "year", "week", "quarter", "company", "everyone", "today's", "this", "last", "next"}


def mentions_someone_else(text: str, me: Person | None, directory: Directory, groups: bool = True) -> bool:
    """True if the message is about another person: a name in the directory that is not the asker,
    a word like 'colleague' / 'her', or a possessive such as "rahul's". With groups=True, 'everyone' and
    'all employees' count too (used for records; not for pay, where "do all employees get a bonus" is a policy question)."""
    cleaned = basic_clean(text)
    found = directory.find(text)
    if found and not (me and me.employee_id in found[1]):
        return True
    if OTHER_PERSON.search(cleaned) or (groups and OTHER_GROUP.search(cleaned)):
        return True
    for word in re.findall(r"\b([a-z]+)'s\b", cleaned):
        if word not in NOT_A_PERSON and not (me and word in basic_clean(me.full_name).split()):
            return True
    return False


# ------------------------------------------------------------------ everything at once
class SlotExtractor:
    """Finds every slot in one message. Data tables are read once."""

    def __init__(self, directory: Directory | None = None):
        self.directory = directory or Directory()
        self.departments = department_names()
        self.titles = job_titles()

    def extract(self, raw: str, cleaned: str, today: date) -> dict:
        slots = {}
        found = {
            "month": extract_month(raw, cleaned, today),
            "period": extract_period(cleaned, today),
            "leave_type": extract_leave_type(cleaned),
            "job_title": extract_job_title(cleaned, self.titles),
            "department": extract_department(raw, cleaned, self.titles),
        }
        if found["period"] and found["month"] and len(found["period"]) == 1:   # "next month" is both
            found["month"] = None
        person = self.directory.find(raw)
        if person:
            found["employee"] = person[1]            # a LIST: two people can share a name
        slots.update({k: v for k, v in found.items() if v})
        return slots

    def department_label(self, dept: str) -> str:
        return "the whole company" if dept == "ALL" else self.departments.get(dept, dept)
