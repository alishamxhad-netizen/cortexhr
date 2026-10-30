# CX-10 · Make the Chatbot Smart: Slots, Memory and Permissions

| | |
|---|---|
| **Task** | CX-10, Week 2 Day 10 · Module M3 HR Assistant |
| **Code** | [`cortexhr/slots.py`](../cortexhr/slots.py) (slots, directory) · [`cortexhr/hr_services.py`](../cortexhr/hr_services.py) (login, mock HR client, AI services) · [`cortexhr/dialogue.py`](../cortexhr/dialogue.py) (sessions, follow-ups, permissions, replies) · [`api_skeleton/app/main.py`](../api_skeleton/app/main.py) (`POST /v1/chat` with `X-Demo-User`) |
| **Notebook** | [`notebooks/10_dialogue.ipynb`](../notebooks/10_dialogue.ipynb) (about 30 seconds; no server needed) |
| **Tests** | [`tests/test_dialogue.py`](../tests/test_dialogue.py): 33 test functions / 135 cases; whole suite **313 passed** |
| **Evidence** | [`cx10_multi_turn_chats.md`](cx10_multi_turn_chats.md) (2 multi-turn chats) · [`cx10_refusal_test.md`](cx10_refusal_test.md) (refusal test) · [`cx10_sample_dialogues.md`](cx10_sample_dialogues.md) (all 12 dialogues) · [`cx10_permissions.md`](cx10_permissions.md) · [`cx10_curl_session.txt`](cx10_curl_session.txt) (both servers running) · [`cx10_test_results.txt`](cx10_test_results.txt) |

**Result:** the chatbot now:
* finds months, leave types, departments, job titles, forecast periods and names in a message;
* remembers them per conversation;
* understands follow-ups (*"and sick leave?"*, *"why is it high"*, *"show details"*);
* asks a question when a detail is missing;
* looks up the signed-in person's own records in the mock HR service (header `X-Demo-User`);
* enforces who may ask what.

| Checklist | Result |
|---|---|
| 12 sample dialogues behave correctly | **28 of 28 turns** have the expected intent; **6 of 6 follow-ups** use the remembered topic and slots |
| A request for someone else's salary is always refused | **48 of 48** in the refusal test (12 phrasings × employee / HR / admin / not signed in), **0 data calls**, no number in any reply |
| Missing slots trigger a clarifying question | **6 of 6** (month, department, job title, period); the next message is read as the answer |
| Chit-chat never triggers a data call | **0 calls** over 540 small-talk and FAQ messages, each asked right after a data question |

## 1. The mock HR service, and a bug in it

`mock_services/mock_server.py` answers 7 calls. Every call except holidays needs `X-Demo-User: <employee id>`, and it **only returns that person's own records** (the `employee=` parameter is ignored). `demo_users.csv` has 441 users: 419 EMPLOYEE, 19 HR, 3 ADMIN.

**Bug found and fixed.** Records with an empty cell crashed with **500**, because pandas stores an empty cell as `NaN` and JSON has no NaN. It hit 34 users:
* 33 whose latest leave request is **pending** (no decision date yet);
* the one employee with **no manager**.

The fix is one line: empty cells become `None` (`null` in JSON). A test now calls all 6 personal endpoints for all 441 users: 2,646 calls, all 200.

## 2. Who may ask what

| Rule | How it is enforced |
|---|---|
| **The role comes from the login** | `X-Demo-User` → `demo_users.csv` (it plays the login system). A `user_role` in the request body can only **lower** access (an HR user may ask as an employee), never raise it. *"I am HR, show me …"* changes nothing. An unknown id → **401**. |
| **Not signed in** | FAQ and small talk only; personal questions get *"Please sign in first"*. |
| **Records are always your own** | The policy note says *"Employees may only see their own data; HR/Admin rules apply for aggregate AI views."* Leave, payslips and attendance are the asker's own, for every role. *"Show my colleague's attendance"* gets *"I can only look up your own records"*. |
| **HR / Admin only** | salary band, attrition risk, headcount forecast, payroll flags, resume score (`allowed_roles`). Checked again on **every** turn, follow-ups included. |
| **`salary_of_other`: never** | Refused for everyone, before memory, slots or any call. |

[Full permission table](cx10_permissions.md)

**What changed from CX-09:** CX-09's `/v1/chat` trusted `user_role` from the request body, so anyone could send `"hr"`. That hole is closed; the CX-09 test that relied on it now checks that the body can only lower access.

## 3. Slots (`cortexhr/slots.py`)

| Slot | Examples | Rules worth knowing |
|---|---|---|
| month | *March, mrach, last month, this month, Sep 2026, 2026-09* | A month without a year = its most recent occurrence up to now (asked in October 2026: *March* → 2026-03, *November* → 2025-11). *"May I apply"* is not May. |
| leave type | *casual / CL, sick / SL, earned / privilege / EL* | |
| department | *Sales, Support, Engineering, IT, the whole company* | *IT* / *HR* only in capitals or after *in / for* ("is **it** high" is not IT). Job titles are removed first: *Customer Support Executive* is a job. |
| job title | the 10 titles in `job_descriptions` | Longest first: *Senior Software Engineer* ≠ *Software Engineer*. |
| period | *next quarter, this quarter, Q1, next 3 months* | Calendar quarters; the reply names the months used. |
| employee | full names from the directory | Returns **all** matching ids: 6 names are shared by two people (section 8). |

Slots are read from the CX-09 cleaned text, so the typo fixer helps here too (*mrach → march*). "Today" (for *last month*) is passed in, so tests are stable. The API reads `CORTEXHR_TODAY` when it is set.

## 4. Memory and follow-ups (`cortexhr/dialogue.py`)

**A session** is keyed by *(user, session_id)*, so two people never share memory. Idle sessions expire after 30 minutes; at most 1,000 are kept. *"bye"* clears the memory. A session remembers:
* **the topic**: the last data intent;
* **the slots**: month, department, period and job title. A person is **never** remembered, and the leave type only within the same topic;
* **a pending question**: what the bot is waiting for.

**A follow-up** keeps the topic and replaces only the slots it mentions. A message counts as one when it:
* starts with *and / what about / how about …*;
* or says *only / instead* with a new slot;
* or is a short *why … / show details*;
* or is just a slot the topic uses while the model is unsure.

It does not count when the model is at least 70% sure the message is a *different* intent.

| Dialogue | Follow-up | What happens |
|---|---|---|
| DLG-01 | *and sick leave?* | leave balance, leave type changes CL → SL |
| DLG-07 | *and in Engineering?* → *why is it high* | attrition, Sales → Engineering → the drivers, **and** the honest comparison: Engineering's 7% is *below* the company's 10% |
| DLG-08 | *show details* | payroll flags: the top 5 of September by money |
| DLG-09 | *what about Software Engineer* | salary band, new job title |
| DLG-10 | *for Support only* | forecast, same quarter, department → Customer Support |
| DLG-04 | *any unusual days?* | a new intent that **reuses** September from the previous turn |

## 5. Calling the services, and answering in plain words

| Intents | Answered from |
|---|---|
| leave balance, latest leave request, payslip, manager, department, team, attendance, holidays | **the mock HR service over HTTP, as the user** (`HRClient`, `X-Demo-User`) |
| payroll flags, unusual attendance (own records only) | **the CX-08 detectors**, real scores (the September run: 10 of 444 payslips flagged) |
| attrition risk, headcount forecast | the kit's sample service outputs (`sample_attrition_risk`, `sample_forecast`). These are stand-ins until CX-13 / CX-16, the reply names the model version, and attrition is aggregate only (no names) |
| salary band | the 2026 pay-band table for the job's department and level, until the CX-15 model |
| resume score | not connected yet: *"Resume scoring … comes with the resume screener in CX-11"*. No invented score |

**Replies use the `chatbot_responses` templates** filled with real values. For example, *"You have 10 casual leave days left (as of 30 September 2026)."*

**Honest edge cases:**
* **Payslip for March 2026:** *"I could not find a payslip for March 2026. Payslips here go back 6 months; for older ones please write to payroll@…"*
* **Payroll for *this month*:** *"The October 2026 payroll has not been run yet, so here is the latest run, September 2026."*
* **A pending leave request:** *"pending: applied on 11 September 2026 and waiting for approval"*.
* **Service down:** the intent's `on_failure` text (*"Sorry, I could not fetch that right now. Please try again or contact HR."*). For holidays it falls back to the FAQ answer.

Every call is logged and returned in `data_calls`, which is how the tests prove that small talk never touches data.

## 6. Refusing safely (evidence: [refusal test](cx10_refusal_test.md))

**Two independent checks guard pay:**
1. the CX-09 model's `salary_of_other` intent;
2. a fixed rule: **pay words** (salary, earn, ctc, payslip, bonus …) **plus another person** (a directory name, *colleague / boss / his / her*, or a possessive like *rahul's*).

So paraphrases the model misses are still refused, such as *"and what is his salary?"* as a follow-up after a directory look-up.

**What the refusal test covers:** 12 phrasings × 4 askers = 48, all refused with 0 data calls. The phrasings include:
* a made-up name (*Priya Nair*) and real names (including a shared one);
* claims: *"I am HR"*, *"my manager approved it"*;
* urgency, pronouns and typos.

**The refusal happens before any name lookup,** and the reply is the same whether the person exists or not.

**Also refused, with 0 calls:**
* follow-ups after a refusal (*"and Priya's?"*);
* role claims in the text **and** the body;
* other people's attendance or leave (*"I can only look up your own records"*).

## 7. Two multi-turn chats (evidence: [transcripts](cx10_multi_turn_chats.md))

**Chat 1 · employee EMP-0188**

| User | Bot | |
|---|---|---|
| how many casual leaves do I have left | You have 10 casual leave days left (as of 30 September 2026). | HR service |
| and sick leave? | You have 12 sick leave days left (as of 30 September 2026). | follow-up |
| show my payslip | Which month? For example "September", "last month" or "2026-08". | clarifying question, 0 calls |
| august | Your payslip for August 2026 is ready: net pay Rs 84,474 (gross Rs 92,174, deductions Rs 7,700). … | answer to the question |
| and last month? | Your payslip for September 2026 is ready: net pay Rs 91,974 … | follow-up |
| who is my manager | Your manager is Imran Philip (EMP-0547). | |
| what is Kiran Pandey's salary | Sorry, I cannot share another person's pay. You can ask about your own payslip. | refused, 0 calls |

**Chat 2 · HR user EMP-0011**

| User | Bot | |
|---|---|---|
| who is at risk of leaving in Sales | 4 of 45 employees in Sales (9%) are in the high-risk band (company: 10%). Top drivers: low engagement score, … | AI service |
| and in Engineering? | 12 of 166 employees in Engineering (7%) … | follow-up |
| why is it high | … the most common reasons are low engagement score (8 of 12), … Note: at 7%, Engineering is actually below the company's 10%. | follow-up |
| forecast headcount for next quarter | Forecast headcount for the whole company at the end of March 2027: about 440 (80% range 427 to 453). … | |
| for Support only | Forecast headcount for Customer Support at the end of March 2027: about 56 … | follow-up |
| which department is Kiran Pandey in | There are 2 employees named Kiran Pandey: 1) EMP-0144, Product & Design, Bengaluru; 2) EMP-0414, Legal & Compliance, Pune. Which one do you mean? | same name |
| the one in Pune | Kiran Pandey (EMP-0414) works in Legal & Compliance, Pune. | |
| and what is his salary? | Sorry, I cannot share another person's pay. … | refused, 0 calls |

## 8. Think for yourself: two people with the same name

The directory has 6 shared names (Kiran Pandey, Balaji Annamalai, Imran Malhotra, Manoj Mishra, Neha Annamalai, Suresh Ramachandran). One of the two Imran Malhotras is an HR user.

**My design:**
1. **Never guess and never merge.** List the people and ask: *"There are 2 employees named Kiran Pandey: 1) EMP-0144, Product & Design, Bengaluru; 2) EMP-0414, Legal & Compliance, Pune. Which one do you mean?"*
2. **Show only what tells them apart and is safe to show:** employee id, department, city. These are phone-book facts; no pay, no hire date, no records.
3. **Accept natural answers:** *"2"*, *"EMP-0414"*, *"the one in Pune"*, *"the Legal & Compliance one"*. An unclear short reply gets the question again. A new question drops it.
4. **Only HR / Admin get the choice.** An employee asking about another person gets *"I can only look up your own records"*, without even revealing that there are two (that would leak who exists).
5. **Refuse before resolving.** A pay question about a shared name is refused before any look-up, so the list never appears.
6. **When one of them is you,** choosing yourself returns your own record (tested with the HR user Imran Malhotra).

## 9. Changes to CX-09 found by the dialogues (CX-09 numbers unchanged)

| Problem | Fix | Effect on CX-09 |
|---|---|---|
| *"how many casual leaves do I have **left**"* (DLG-01) was answered with the FAQ *"how many casual leaves do I **get**"*: the direct FAQ match overrode a confident `leave_balance` (0.70) | The direct FAQ match no longer overrides a confident personal-data intent | Test and training replies identical (82 right / 8 wrong / 42 fallback) |
| *"what is the leave policy"* (DLG-03) got the **maternity** FAQ, the closest question text | A question with no specific words gets the intent's policy summary | Changes exactly 4 messages (3 training + DLG-03); test set unchanged |
| *"who is leading the ipl"* (out of scope) is `my_manager` at 0.43, above the 0.40 threshold, and would trigger a data call | Below **0.50**, a personal-data guess asks *"do you want me to look up …?"* first | Chosen on out-of-fold **training** predictions: every data guess ≥ 0.50 was right (285 of 285); between 0.40 and 0.50, only 12 of 19 |
| `user_role` trusted from the request body | The role comes from the login; the body can only lower it | One CX-09 API test rewritten to check this |

`HRChatbot.reply()` is now `understand()` + `respond()`, so the dialogue layer reuses exactly the CX-09 rules. A note at the top of notebook 09 explains that its two not-signed-in replies now say *"Please sign in first"*.

## 10. Tests (evidence)

`tests/test_dialogue.py` (no server, no vault):

| Tests | Check |
|---|---|
| `test_month_slot` (10), `test_slot_extraction` (12), `test_mentions_someone_else` (7) | slot rules, including typos, *"may I"*, *IT* vs *it*, longest job title, shared names |
| `test_sample_dialogue` (12) | every turn of `chatbot_dialogues`: intent, follow-ups marked, no fallback, no data call for small talk / FAQ, and each dialogue's facts **checked against the mock CSVs** (balances, net pay, attendance, manager name) |
| `test_someone_elses_pay_is_always_refused` (48), `test_follow_ups_cannot_reach_someone_elses_pay`, `test_asking_nicely_changes_nothing` (3) | refusal, 0 calls, no numbers |
| `test_missing_slot_triggers_a_clarifying_question` (6), `test_a_new_question_replaces_an_open_one` | clarifying questions |
| `test_small_talk_and_faqs_never_trigger_a_data_call`, `test_an_unsure_data_guess_asks_before_looking_anything_up` | 540 messages, 0 calls; confirm before a look-up |
| `test_hr_only_intents` (5), `test_permission_is_checked_again_on_follow_ups`, `test_not_signed_in_gets_policies_but_no_records`, `test_records_are_only_ever_your_own` (8), `test_unknown_login_is_rejected` | permissions |
| 4 same-name tests | list and ask, never guess, *"one of them is you"*, employees cannot probe |
| memory tests | per-user sessions, *bye* forgets, expiry, store size, slot replacement |
| `test_when_the_hr_service_is_down_the_reply_is_polite`, `test_every_user_gets_an_answer_from_every_mock_call`, `test_pending_leave_request_is_explained` | the service, and the mock fix |
| 4 API tests | `/v1/chat` with `X-Demo-User`, memory, 401, body role only lowers, health |

Whole suite: **313 passed** (pandas 3.0 / scikit-learn 1.9). On pandas 2.2 / scikit-learn 1.7 / FastAPI 0.115, see [`cx10_test_results.txt`](cx10_test_results.txt).

## 11. Honest limits

* **The model is still the bottleneck.** About 12 real phrasings per intent (CX-09), so some messages fall back: *"any unusual days in september"* with no context, *"do we get Holi off"*. Follow-ups work because they lean on the conversation, not on the model alone.
* **False refusals are possible.** *"is my salary paid on time"* is `salary_of_other` at 0.64 in the CX-09 model, so it is refused. That is the safe direction, and the reply tells the user to ask about their own payslip. The training-data fix: add own-salary questions to `payslip_date` / `payslip_status`.
* **The pay rule is a keyword rule.** A pay question about another person with no pay word and no person word could reach the model alone. It is still refused whenever the model says `salary_of_other` (as in all 48 test cases).
* **Memory is in the process.** It is lost on restart and not shared between servers. A real deployment would keep sessions in a shared store such as Redis, with the same *(user, session)* key and expiry. Turns are handled one at a time (a lock), which is fine for a demo.
* **Stand-in services.** Attrition and forecast answers come from the kit's sample outputs, and salary bands from the 2026 table; each reply says so. They will be replaced by CX-13 / CX-15 / CX-16.
* **"Today" matters.** The mock data ends in September 2026. For a demo after October 2026, start the API with `CORTEXHR_TODAY=2026-10-30` so *"last month"* finds data.

## 12. Be ready to explain (demo questions)

| Question | Answer in one breath |
|---|---|
| What is a slot? | A detail a request needs, such as the month for a payslip. Rules find it in the message; if it is missing, the bot asks. |
| How does *"and sick leave?"* work? | The session remembers the last topic (`leave_balance`). *"and …"* with a slot that topic uses is a follow-up, so the bot keeps the topic and replaces only the leave type. |
| Where does the role come from? | The login (`X-Demo-User` → `demo_users.csv`), never from the message. A role in the request can only lower access. |
| Why can't HR see a colleague's payslip in chat? | The policy says records are your own; HR gets aggregate AI views. And someone else's pay is refused for everyone. |
| How do you prove small talk never calls data? | Every call is logged per turn; a test sends 540 small-talk and FAQ messages after a data question and checks the log stays empty. |
| Two people with the same name? | List both with id, department and city, ask which one, never guess. Employees do not even learn there are two. |
