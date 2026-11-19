# CX-19 · Stranger test and phone test

The checklist asks: **"A stranger can use it without help."** Only a real person can show that, so this sheet records
what actually happened with the live console (https://cortexhr-console-seop.onrender.com), in my words. Filled in on
19 Nov 2026.

## How I planned to run it
1. **Who:** someone who has never seen CortexHR and does not work in HR or IT (a friend or family member).
2. **What they get:** only the console link, on their own phone or laptop, and one sentence: "This is a demo HR tool
   with made-up people; please try the three tasks below and think aloud."
3. **What I do:** watch and write down; **I do not help or point**. If they are stuck for 2 minutes, the task counts as
   "not done without help", and only then may I help.
4. **Three tasks** (read out one at a time):
   * **A.** "Find the person most likely to leave in the Marketing department, and tell me the main reason."
   * **B.** "Ask the HR assistant how many casual leave days you have left." (as the employee)
   * **C.** "Find out whether anything looks wrong in February's payroll, and how much money is at risk."
5. **Afterwards, three questions:** What was confusing? What did you think "AI-generated, for human review" means?
   Would you trust these numbers to make a decision on their own?

## What actually happened
A lighter test than planned: one person, **on my phone**, **with no set tasks** (I did not give him A, B and C). He
explored the tabs on his own. In my words: **"he could easily understand the content and what it meant."** **He did not
notice the label "AI-generated, for human review"**, although it is on every AI answer. Not timed.

## Results
| | |
|---|---|
| Date, time | 19/11/2026, morning (before 11:34 IST) |
| Person (first name or "friend", no personal details) | a stranger who had not seen CortexHR (no personal details recorded) |
| Device and browser | my phone (the same one as in the phone test below) |
| The console was asleep when they opened it? (waited how long) | not recorded |

| Task | Done without help? | Time | Where they hesitated or what they tried first |
|---|---|---|---|
| A. Most likely to leave in Marketing, main reason | not given | not timed | he explored the tabs freely instead |
| B. Casual leave days left | not given | not timed | |
| C. February's payroll: anything wrong, money at risk | not given | not timed | |

**What was confusing (their words):** nothing that he mentioned. My summary: he could easily understand the content
and what it meant.

**What they think "AI-generated, for human review" means:** he did not notice the label.

**Would they trust the numbers on their own?** not asked.

**What I will change because of it** (each change: a console-only commit, so only the console redeploys): the label is
on every AI answer (the tests and the live screenshots show it), but a first-time reader did not notice it, so it is not
yet doing its job. Next improvement: make it stand out, for example as a coloured box at the top of each answer instead
of a bold line. **Not changed yet.**

## Phone test
| Check on a real phone | OK? | Notes |
|---|---|---|
| The page fits the screen (no sideways scrolling, text readable) | ✅ | [phone screenshots](figures/cx19_live_phone.jpg) |
| The ••• button shows the other tabs | ✅ | the menu lists the other 5 tabs (same screenshots) |
| People at risk: cards readable | ✅ | |
| HR assistant: typing and Send work, the keyboard does not hide the answer | ✅ | |
| Forecast: the chart and the table are readable | ✅ | |
| Phone model and browser | | not recorded |
