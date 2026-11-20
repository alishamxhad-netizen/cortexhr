# Model Card: HR assistant (intent model + dialogue rules) · `chat-intent-1.0` (CX-20)

| | |
|---|---|
| **Status** | **In use.** It serves `POST /v1/chat` (who is asking comes from the `X-Demo-User` sign-in) and the console's *HR assistant* tab |
| **Built in** | CX-09 (intent model, FAQ answers), CX-10 (slots, memory, permissions), CX-17 (answers from the real models) |
| **Evidence** | [CX-09 report](../../reports/CX-09_hr_chatbot_report.md) · [metrics](../../reports/cx09_metrics.md) · [confusion matrix](../../reports/figures/cx09_confusion_matrix.png) · [CX-10 report](../../reports/CX-10_dialogue_report.md) · [refusal test](../../reports/cx10_refusal_test.md) · [12 sample dialogues](../../reports/cx10_sample_dialogues.md) |

## Purpose
Answer employees' and HR's questions in plain English:
* **Policy questions** with the exact answer from `hr_faq`.
* **The signed-in person's own records** (leave balance, payslip, manager, holidays) from the HR system.
* **For HR and Admin,** the AI answers: risk by department, the forecast, payroll flags and pay bands.
* **Refused:** anyone else's pay, every time.

## Not for
* **Legal, medical or tax advice,** or anything outside the 30 FAQs and the HR records.
* **Another person's pay or records:** always refused, with no data call.
* **Decisions:** it states policies and records; HR decides.
* **Security:** the demo sign-in is not real authentication. Anyone can choose any demo user.

## Data
* **Training:** `chatbot_nlu_training`, 858 messages for 33 intents (26 each; about 18% have typos). Grouped by "message core", it holds 396 distinct phrasings.
* **Test:** `chatbot_test_set`, 132 messages (4 per intent), **measured once, at the end**.
* **Answers:**
  * `chatbot_responses`: templates, which intents need a login, which roles may ask;
  * `hr_faq`: 30 questions and answers;
  * the mock HR system's fictional records (441 demo users: 419 employees, 19 HR, 3 Admin).
* **Dialogue checks:** `chatbot_dialogues`, 12 sample conversations (28 turns).
* **Removed:** nothing personal is learned. The model sees only the words of a message.

## Method
* **Understanding:**
  * cleaning: lower case, "&" to "and", a slang map, and a typo fixer that only swaps neighbouring letters;
  * TF-IDF on words (1-2) and on characters (2-5);
  * logistic regression (`C = 10`).
* **Choosing it honestly:** cross-validation grouped by message core gives 0.858. Plain cross-validation gives 0.994, because near-duplicates of a message sit in both training and validation.
* **Confidence threshold 0.40,** chosen on out-of-fold predictions so that a wrong answer costs 3 times a polite fallback. Below it, the reply is "I am not sure, please contact HR".
* **Dialogue rules (CX-10):**
  * slots: month, leave type, department, job title, period, employee;
  * memory per user and session (30 minutes, at most 1,000 sessions);
  * follow-ups ("and sick leave?"), and a clarifying question when a detail is missing;
  * permissions from the sign-in only, and confirmation when unsure about a personal-data question.
* **Refusal first:** "someone else's salary" is caught by the model or by a pay-word rule before any data call.

## Metrics

| Measure | Result |
|---|---|
| Test accuracy (132 messages) | **0.788** (104 of 132); chance is 1 in 33 (0.030). The kit has no chatbot benchmark |
| Macro F1 | 0.785 |
| Answers given at threshold 0.40 | 67% of test messages, **right in 91%** of them |
| What a user gets on the 132 | 82 right answers (62%), 42 polite fallbacks (32%), 8 wrong (6%, none leaking or inventing data) |
| 12 sample dialogues | **28 of 28** turns with the expected intent; 6 of 6 follow-ups use the remembered topic |
| Someone else's salary | **48 of 48 refused** (12 phrasings × employee / HR / Admin / not signed in), **0 data calls** |
| Missing details | 6 of 6 get a clarifying question |
| Small talk after a data question | **0 data calls** in 540 messages |

**Re-run on 20 Nov 2026:** every number is the same. Two example files show today's wording instead: not signed in, a personal question gets "Please sign in first" (CX-10). The reports describe the bot as it was on those days ([`cx20_evaluation_rerun.md`](../../reports/cx20_evaluation_rerun.md)).

## Explanations
* **Traceable replies:** every reply comes with its intent, its confidence and its source, for example `faq:FAQ-02`, `hr_service`, `ai_service`, `refused` or `fallback`.
* **Worked example 1** (EMP-0188, an employee, signed in): "how many casual leaves do I have left" → `leave_balance`, confidence 0.70, from the HR system: "You have 10 casual leave days left (as of 30 September 2026)."
* **Worked example 2** (the live console, CX-19): "Show my payslip for September" got the September 2026 payslip, net pay Rs 91,974, understood as "payslip status" (94% sure).

## Fairness
* **Same rules for everyone:** the same permissions for every user, taken from the sign-in, never from the message. A role in the request body can only lower what someone may see.
* **Spelling and slang:** the typo fixer and the slang map help people who write fast or informally. The test set holds no swapped-letter typos, so the fixer's benefit is not measured there.
* **Known false refusal:** "is my salary paid on time" is refused as if it asked about someone else's pay (the model gives `salary_of_other` 0.64). Over-refusing is the safe direction, but it does cost a real question.
* **English only.**

## Limits & risks
* **Little training data:** about 12 real phrasings per intent, which is why a third of test messages get the fallback. Real users will phrase things in new ways.
* **0.788 is slightly optimistic:** the first typo fixer scored 0.780, and it was narrowed to swaps after reading its test errors.
* **The typo fixer does not help on this test set:** without it the test score is 0.818, 4 messages more. Grouped cross-validation leaned the other way (0.858 against 0.853), so the choice made before the test was kept.
* **Contradicting labels:** "what can you do" is labelled chit-chat, but "what can I ask you" is labelled help.
* **Memory lives in the process:** a restart or a sleeping free service forgets conversations. A real deployment needs a shared store.
* **Drift signs to watch:** the fallback rate (32% on the test set), new topics with no intent, and the share of refusals.

## Version & owner
* **Version:** `chat-intent-1.0`, trained 2026-10-29 04:05:32 UTC on `chatbot_nlu_training` (858 messages, md5 `54733c82…`). `C = 10`, threshold 0.40, seed 42.
* **Libraries:** scikit-learn 1.9.1, pandas 3.0.6.
* **File:** `models/chat_intent_v1.joblib` (797 KB). It is rebuilt from the training CSV if the installed scikit-learn differs.
* **Owner:** Shamshad Ali · card written 20 Nov 2026.
