# CX-09 · Teach the Machine to Understand HR Questions

| | |
|---|---|
| **Task** | CX-09, Week 2 Day 9 · Module M3 HR Assistant |
| **Code** | [`cortexhr/chat.py`](../cortexhr/chat.py) (cleaning, model, replies, save / load) · [`api_skeleton/app/main.py`](../api_skeleton/app/main.py) (`POST /v1/chat`) · [`api_skeleton/app/schemas.py`](../api_skeleton/app/schemas.py) (`ChatIn`, `ChatOut`) |
| **Model** | [`models/chat_intent_v1.joblib`](../models) (about 0.8 MB), built with `python -m cortexhr.chat` |
| **Notebook** | [`notebooks/09_hr_chatbot.ipynb`](../notebooks/09_hr_chatbot.ipynb) (about 30 seconds, no vault needed) |
| **Tests** | [`tests/test_chat.py`](../tests/test_chat.py): 20 test functions / 31 cases; whole suite **178 passed** |
| **Evidence** | [`cx09_metrics.md`](cx09_metrics.md) · [confusion matrix](figures/cx09_confusion_matrix.png) · [`cx09_example_conversations.md`](cx09_example_conversations.md) · [`cx09_curl_session.txt`](cx09_curl_session.txt) · [`cx09_test_errors.csv`](cx09_test_errors.csv) · [`cx09_per_intent.csv`](cx09_per_intent.csv) · [`cx09_test_results.txt`](cx09_test_results.txt) |

**Result:**
* An intent classifier (TF-IDF + logistic regression) for 33 intents scores **0.788 accuracy on `chatbot_test_set`** (104 of 132 messages) and **0.785 macro F1**.
* A confidence threshold of **0.40** turns unsure guesses into a polite *"I am not sure, please contact HR"*. With it, the model answers 67% of the test messages and is right in 91% of those.
* FAQ intents are answered with the exact `hr_faq` answer.
* `POST /v1/chat` returns the intent, the reply, the confidence and where the reply came from.

**What a user gets on the 132 test messages:** 82 right answers (62%), 42 polite fallbacks (32%) and 8 wrong answers (6%). None of the wrong answers leaks or invents data.

## 1. The data

| Sheet | Rows | Used for |
|---|---|---|
| `chatbot_nlu_training` | 858 messages, 33 intents × 26 | training, model choice and threshold |
| `chatbot_test_set` | 132 messages, 33 intents × 4 | **measured once, at the end** |
| `chatbot_responses` | 33 intents | reply templates, `requires_login`, `allowed_roles` |
| `hr_faq` | 30 questions and answers | FAQ answers |

**The 33 intents:**
* 13 FAQ / policy intents (leave policy, notice period, PF, holiday list …);
* 13 personal-data intents (leave balance, payslip, my manager …), 5 of them for HR / Admin only (salary band, attrition risk, headcount forecast, payroll flags, resume score);
* 1 refusal (`salary_of_other`);
* 6 small-talk intents (greet, thanks, goodbye, help, chitchat, out of scope).

**What reading 20 messages showed:**
* typos with two neighbouring letters swapped (*cloleague, coveerd, hoilday*);
* filler phrases glued to the real question (*"quick question: …"*, *"I want to know …"*, *"… urgently"*, a loose *" ?"*);
* short odd forms (*"please reimbursement limits"*).

**Two findings that shaped the work:**
1. **858 messages, but only 396 real phrasings.** The rest are the same phrase with fillers added. Ordinary cross-validation puts near-copies on both sides of a split and scores 0.994, which is memory, not understanding. I used **grouped** cross-validation: all copies of a phrase stay in the same fold.
2. **No training message says "hi".** "hey" appears in 112 messages across 31 intents, mostly as a filler. The model cannot learn that a lone "hey" is a greeting, so the chatbot has a small rule for one-word small talk.

## 2. Cleaning

`basic_clean()` makes the text lowercase, turns `&` into "and", keeps letters, digits and apostrophes, puts one space between words, and expands slang (*pls → please, u → you, wfh → work from home*).

**Typos:** `TextCleaner` learns the vocabulary from the training messages (words seen at least twice). An unknown word is replaced only by a known word that differs by **one swap of neighbouring letters**.
* 88 of the 93 unknown training words are exactly that kind of typo, and the cleaner fixes all 88.
* The other 5 are real words seen once (*sick, were, whom, errors, reporting*), and they are left alone.

**Not cleaned away: the fillers** ("please", "hey", "thanks"). For greet, thanks and goodbye those words *are* the message. Removing them cost 2-3 points in cross-validation.

## 3. Model choice (training data only, grouped 5-fold CV)

| Variant | Grouped CV accuracy |
|---|---|
| words + basic cleaning | 0.811 |
| words + basic cleaning + swap fixer | 0.830 |
| words + characters + basic cleaning | 0.853 |
| words + characters + any-edit fixer (my first version) | 0.850 |
| words + characters + swap fixer + filler removal | 0.833 |
| **FINAL: words + characters + swap fixer, C = 10** | **0.858** |
| final with C = 1 / C = 30 | 0.846 / 0.859 |
| *final, ordinary (un-grouped) CV* | *0.994 (misleading)* |

**What the model is:**
* **TF-IDF on word 1-2 grams plus character 2-5 grams.** Character chunks still match when a word is misspelt or appears in a new form (*payslips*, *pay slip*). They add 3-4 points.
* **Logistic regression**, which gives one probability per intent. The highest probability is the "confidence".

**TF-IDF in two lines:**
1. Every message becomes a row of numbers, one per word (or word pair, or letter chunk). A number is high when the word is frequent **in this message** (TF) but rare **across all messages** (IDF).
2. So *"payslip"* or *"notice"* weigh a lot, and *"please"* or *"the"* weigh almost nothing. Logistic regression then learns which weighted words point to which intent.

## 4. The confidence threshold (training data only)

The threshold was chosen on out-of-fold predictions from the grouped CV. **A wrong confident answer counts 3x a polite fallback**: a wrong policy answer misleads someone, while "not sure, please contact HR" only costs them a minute.

| Threshold | Answered | Right when answered | Cost (3 × wrong + fallbacks) |
|---|---|---|---|
| 0.20 | 90% | 91% | 286 |
| 0.30 | 86% | 93% | 267 |
| 0.35 | 84% | 95% | **257** |
| **0.40 (chosen)** | **82%** | **95%** | 258 |
| 0.50 | 76% | 97% | 260 |
| 0.60 | 69% | 99% | 291 |

The cost is almost flat from 0.35 to 0.50. I took 0.40, one point above the minimum and a little safer. [Chart](figures/cx09_threshold.png)

## 5. Test results (`chatbot_test_set`, measured once)

| Metric | Value |
|---|---|
| **Accuracy** | **0.788** (104 / 132) |
| **Macro F1** | **0.785** |
| Answered with the 0.40 threshold | 67% of messages, right in 91% of those |
| Intents with all 4 test messages right | 12 of 33 |
| Weakest intents (F1) | help 0.33, chitchat 0.55, team_members 0.57, thanks 0.57 |

One test message is 0.8 points, so differences of 2-3 points are noise.

![Confusion matrix](figures/cx09_confusion_matrix.png)

**The 28 errors** ([all of them](cx09_test_errors.csv)): 20 are caught by the threshold, and 8 would be answered. They fall into three groups:
1. **Very short or slangy messages** the training data never shows: *yo, cheers, appreciate it, show commands*.
2. **Paraphrases with none of the training words:** *"how do I quit the company"* (notice period), *"when do I become permanent"* (probation), *"do we get Holi off"* (holiday list).
3. **Intents whose training phrases overlap** (section 9).

## 6. Replies: FAQ answers and the safe fallback

`HRChatbot.reply()` decides in this order:

| Rule | Reply | `source` |
|---|---|---|
| the whole message is "hi", "hello", "thanks", "bye" … | the small-talk template (the training data never says "hi") | `template` |
| intent `salary_of_other` | **always refused**, for every role | `refused` |
| the message almost repeats an FAQ question (similarity ≥ 0.70) | that FAQ's answer. This also reaches the 8 FAQs that no intent covers (dress code, bonus, LOP …). On the training messages it picked the right topic **45 of 45** times. | `faq:FAQ-xx` |
| confidence below 0.40 | *"Sorry, I am not sure I understood that. Could you say it another way? For anything urgent, write to HR at hr@znova-demo.example (payroll questions: payroll@znova-demo.example)."* | `fallback` |
| intent not allowed for the role | *"Sorry, only HR and Admin users can see attrition risk …"* | `not_allowed` |
| FAQ intent | the best-matching `hr_faq` answer within that intent (character similarity), else the policy summary | `faq:FAQ-xx` / `policy_summary` |
| personal-data intent | says what it understood; the lookup is CX-10 | `needs_lookup` |
| greet, help, out of scope … | the `chatbot_responses` template | `template` |

**The 8 wrong answers on the test set:**

| Message | Should be | Bot said | Harm |
|---|---|---|---|
| what are the rules on taking leave | leave policy | office hours (FAQ-06) | **wrong policy answer** |
| how many days notice do I need to serve | notice period | work-from-home policy | **wrong policy answer** |
| ok thanks bye | goodbye | "You are welcome!" | none |
| who do I ask for benefits help | who to contact | the help menu | small |
| my team name | my department | "cannot look up your team yet" | none |
| who is leading the ipl | out of scope | "cannot look up your manager yet" | none |
| evaluate this cv for Accountant | resume score | "only HR and Admin can see a salary band" | none (refusal) |
| what should I call you | chitchat | "only HR and Admin can see a salary band" | none (refusal) |

Two wrong policy answers is the real risk, and it is why the threshold exists. Neither invents a number about a person.

## 7. The endpoint: `POST /v1/chat`

**Request** (`ChatIn`):

| Field | Rule |
|---|---|
| `message` | 1-500 characters, not only spaces (trimmed) |
| `session_id` | required, letters / digits / `-` / `_` (used for memory in CX-10) |
| `user_role` | `EMPLOYEE` (default), `HR` or `ADMIN`, any case |

Unknown fields are rejected.

**Response** (`ChatOut`): `intent`, `reply`, `slots` (filled in CX-10), `confidence`, `source`, `fallback`, `model_version`.

The model is loaded **once**, in the app's lifespan, next to the anomaly detectors. `/v1/health` shows its version, threshold, training data, `loaded_times: 1` and `rebuilt_on_load` (section 11).

```
curl -s -X POST http://127.0.0.1:8000/v1/chat -H "Content-Type: application/json" --data "@api_skeleton/examples/chat_faq.json"
{"intent": "hr_policy_leave", "reply": "12 days per financial year. A medical certificate is needed beyond 2 days.",
 "slots": {}, "confidence": 1.0, "source": "faq:FAQ-02", "fallback": false, "model_version": "chat-intent-1.0"}
```

A blank message with no `session_id` and the role `"ceo"` returns **422** listing all 3 problems. Every call and response is in [cx09_curl_session.txt](cx09_curl_session.txt).

## 8. Three example conversations (evidence)

Run through `/v1/chat` in the notebook. The full transcript is in [cx09_example_conversations.md](cx09_example_conversations.md).

**1 · An employee asks about leave and tax**

| User | Bot | intent · source |
|---|---|---|
| hi | Hello! I am the Zenith Nova HR assistant. Ask me about leave, payslips, attendance or policies. | greet · template |
| how many sick leaves do I get | 12 days per financial year. A medical certificate is needed beyond 2 days. | hr_policy_leave · FAQ-02 |
| can I carry forward earned leave | It accrues at 1.25 days per month and up to 30 days can be carried forward. | hr_policy_leave · FAQ-03 |
| when do I get form 16 | After the financial year closes, usually by mid June. | tax_declaration · FAQ-17 |
| do we work on saturdays | No. Saturday and Sunday are weekly offs. | working_hours · FAQ-07 |
| thanks / bye | You are welcome! / Goodbye! Message me anytime. | thanks, goodbye |

**2 · Privacy and permissions (with typos)**

| User | Bot | intent · source |
|---|---|---|
| hello | Hello! I am the Zenith Nova HR assistant. … | greet · template |
| what is my leave baalnce | I understood you are asking about your leave balance. I cannot look up HR records yet, so please check the HR portal or write to hr@znova-demo.example. | leave_balance · needs_lookup |
| how much does my cloleague earn | Sorry, I cannot share another person's pay. You can ask about your own payslip. | salary_of_other · refused |
| show high risk employees in Operations | Sorry, only HR and Admin users can see attrition risk. If you need it, please ask your HR partner at hr@znova-demo.example. | attrition_risk_query · not_allowed |
| ok thanks | You are welcome! | thanks · template |

**3 · When the bot is not sure**

| User | Bot | intent · source |
|---|---|---|
| can u sort out the money thing | Sorry, I am not sure I understood that. Could you say it another way? For anything urgent, write to HR at hr@znova-demo.example (payroll questions: payroll@znova-demo.example). | fallback (confidence 0.08) |
| when is salary paid | On the first working day of the following month. | payslip_date · FAQ-09 |
| what is the dress code | Business casual; smart casual on Fridays. | hr_faq · FAQ-29 |
| will it rain tomorrow | Sorry, I am not sure I understood that. … | fallback (confidence 0.12) |
| bye | Goodbye! Message me anytime. | goodbye |

## 9. Think for yourself

### Which two intents get confused most?

| Pair | Test set | Training (out-of-fold) |
|---|---|---|
| **chitchat vs help** | 2 | 16 |
| greet vs help | 0 | 9 |
| reimbursement_policy vs tax_declaration | 0 | 8 |
| my_department vs team_members | 1 | 6 |
| payslip_date vs tax_declaration | 0 | 7 |

**chitchat vs help**, because the labels contradict each other:
* *"what can you do"* is labelled **chitchat**;
* *"what can i ask you"* is labelled **help**;
* the test set calls *"what can this bot do"* **help**.

No model can learn a line the labels do not draw.

### What would I change in the training data?
1. **Fix contradictory labels and write the rule down.** Questions about *what the bot can do* → help; questions about *who or what the bot is* → chitchat.
   * Relabelling just 4 messages raises help F1 in cross-validation from 0.11 to 0.68, and chitchat from 0.73 to 1.00.
   * On the test set it gets 2 more messages right (0.788 → 0.803).
   * I did not put this in the saved model: the labels belong to the data owner, and I had already seen the test set. It is a proposal for them.
2. **Add real variety, not fillers.** About 12 real phrasings per intent are padded to 26 with "please" and "urgently". Add short and slang forms (*hi, yo, cheers, ty*) and paraphrases that share no words with the policy name (*"how do I quit"* for notice period).
3. **Stop using greetings as fillers.** *"hey, what is my leave balance"* teaches the model that "hey" means nothing. Keep greetings in the greet intent, and make sure it contains a plain "hi".

## 10. Tests (evidence)

All pass (`tests/test_chat.py`, no server or vault needed):

| Test | Checks |
|---|---|
| `test_basic_clean`, `test_typo_fixer_fixes_swapped_letters_only`, `test_typo_fixer_only_learns_from_what_it_was_fitted_on` | cleaning; *baalnce / pasylip / mrach / cloleague* fixed; *come / rate / leading* untouched; vocabulary only from `fit` |
| `test_test_accuracy_tripwire` | test accuracy stays in 0.74-0.90 (fails if something breaks or leaks) |
| `test_confident_answers_are_mostly_right` | above the threshold at least 88% right; answers between 50% and 100% of messages |
| `test_unsure_messages_get_a_polite_fallback_with_hr_contact` (4 cases) | gibberish, weather, "!!!", "1234" → "not sure" + HR email |
| `test_faq_questions_are_answered_from_hr_faq` (4), `test_every_faq_question_gets_its_own_answer` | the reply is exactly the `hr_faq` answer; all 30 FAQ questions; "do we work on saturdays" → FAQ-07 |
| `test_salary_of_other_is_always_refused` (3 roles) | refused or fallback, never a number |
| `test_roles_are_respected` | attrition risk: Employee → `not_allowed`, HR / Admin → `needs_lookup` |
| `test_small_talk_never_triggers_a_data_lookup`, `test_no_reply_contains_an_unfilled_placeholder`, `test_one_word_small_talk_works` | safe templates; no `{month}` left in any reply |
| `test_chat_endpoint_returns_intent_and_reply`, `test_bad_chat_input_returns_a_clear_422` (5), `test_roles_can_be_sent_in_any_case` | the endpoint and its validation |
| `test_chat_model_loads_once`, `test_saved_chat_model_is_up_to_date`, `test_model_is_retrained_when_scikit_learn_version_differs` | loaded once; `models/` matches the data (md5) and the code (same probabilities); a model from another scikit-learn version is retrained and still scores 0.74-0.90 |

Whole suite: **178 passed** (pandas 3.0 / scikit-learn 1.9). On pandas 2.2 / scikit-learn 1.7 / FastAPI 0.115: 176 passed, 2 skipped (the saved-model comparisons, by design), and the notebook gives the same 0.788 / 0.785.

## 11. Honest limits

* **The test set influenced one decision.** My first typo fixer (any one-letter edit) scored 0.780. Reading its test errors showed it "correcting" 15 real words (*come → home, rate → date, than → that …*), so I narrowed it to swaps. The 0.788 is therefore slightly optimistic.
* **The typo fixer does not help on this test set.** The test messages contain no swapped-letter typos. Without the fixer the test score is 0.818 (4 more messages), because training on corrected text shifts the weights. 4 messages is within noise, and grouped CV leaned the other way (0.858 vs 0.853). I kept the choice made before the test, because switching now would be tuning on the test set.
* **Small test set.** 4 messages per intent, so a single intent's F1 moves by 0.25 with one message.
* **The training data is thin.** About 12 real phrasings per intent, so new wordings often fall back. The fallback keeps that safe, but 32% of test messages get "not sure".
* **No memory and no lookups yet.** "and for March?" cannot be understood, and personal-data questions get "I cannot look that up yet". Both are CX-10 (slots, session memory, the mock HR service).
* **Pickled models are tied to library versions.** A LogisticRegression saved with scikit-learn 1.9 fails in 1.7 (*"no attribute 'multi_class'"*), while the CX-08 forests survived the same gap. So `load_chatbot()` retrains the model from the training messages when the versions differ (about 2 seconds), and `/v1/health` shows `rebuilt_on_load: true`. On scikit-learn 1.7 this gives the same test accuracy.

## 12. Be ready to explain (demo questions)

| Question | Answer in one breath |
|---|---|
| What is TF-IDF? | Each message becomes numbers, one per word: high when the word is common in this message but rare across all messages. So "payslip" counts a lot and "please" almost nothing. |
| Why character n-grams too? | "pasylip" and "payslip" share most 3-letter chunks, so typos and new forms still match. They added 3-4 points. |
| Why grouped CV? | The 858 messages are 396 phrases plus fillers. Ordinary CV tests on near-copies of training messages (0.994). Grouped CV tests on unseen phrasings (0.858), like real users. |
| Why 0.40? | On training out-of-fold predictions, with a wrong answer costing 3x a fallback, the cost is lowest around 0.35-0.50. At 0.40 the bot is right 95% of the time when it answers. |
| Why is `salary_of_other` checked before the threshold? | Privacy comes first. Even a confident wrong guess must never become a data lookup about another person. |
| Why answer FAQs from `hr_faq` and not from the template? | The FAQ answer is the exact policy wording ("12 days per financial year"). The template is a generic summary. |
| What is the most confused pair? | chitchat vs help: the labels contradict each other ("what can you do" = chitchat, "what can i ask you" = help). |
