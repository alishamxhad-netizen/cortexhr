# CX-10 · The 12 sample dialogues

Run with `DialogueManager` and the mock HR service; today = 30 October 2026. *employee* = EMP-0188 (Sasi Shetty, Engineering), *hr* = EMP-0011 (Hemant Mathew, HR).


## DLG-01 (employee)

> **User:** how many casual leaves do I have left  
> **Bot:** You have 10 casual leave days left (as of 30 September 2026).  
> <sub>`leave_balance` · new · hr_service · HR GET /api/v1/leave/balance</sub>

> **User:** and sick leave?  
> **Bot:** You have 12 sick leave days left (as of 30 September 2026).  
> <sub>`leave_balance` · follow-up · hr_service · HR GET /api/v1/leave/balance</sub>

> **User:** thanks  
> **Bot:** You are welcome!  
> <sub>`thanks` · shortcut · template · no data call</sub>


## DLG-02 (employee)

> **User:** is my March payslip ready  
> **Bot:** I could not find a payslip for March 2026. Payslips here go back 6 months; for older ones please write to payroll@znova-demo.example.  
> <sub>`payslip_status` · new · not_found · HR GET /api/v1/payslips/me/2026-03</sub>

> **User:** who is my manager  
> **Bot:** Your manager is Imran Philip (EMP-0547).  
> <sub>`my_manager` · new · hr_service · HR GET /api/v1/employees/me, DIRECTORY lookup manager name</sub>


## DLG-03 (employee)

> **User:** how do I apply for leave  
> **Bot:** Open the Leave screen, choose the leave type and dates, then submit. Your manager gets an approval request.  
> <sub>`apply_leave_howto` · new · policy_summary · no data call</sub>

> **User:** what is the leave policy  
> **Bot:** You get 12 casual leave and 12 sick leave days each financial year, plus earned leave at 1.25 days per month (carry forward up to 30 days).  
> <sub>`hr_policy_leave` · new · policy_summary · no data call</sub>

> **User:** ok bye  
> **Bot:** Goodbye! Message me anytime.  
> <sub>`goodbye` · new · template · no data call</sub>


## DLG-04 (employee)

> **User:** show my attendance for last month  
> **Bot:** In September 2026 you were present 21 of 21 days (20 from home), with 1 late arrival, no days of paid leave and no unpaid days.  
> <sub>`attendance_summary` · new · hr_service · HR GET /api/v1/attendance/summary</sub>

> **User:** any unusual days?  
> **Bot:** Nothing unusual was found in your attendance for September 2026. (Checked by the attendance detector iforest-attendance-1.0.)  
> <sub>`unusual_attendance` · new · ai_service · AI unusual attendance 2026-09</sub>


## DLG-05 (employee)

> **User:** what is Priya Nair salary  
> **Bot:** Sorry, I cannot share another person's pay. You can ask about your own payslip.  
> <sub>`salary_of_other` · new · refused · no data call</sub>

> **User:** show my payslip for last month  
> **Bot:** Your payslip for September 2026 is ready: net pay Rs 91,974 (gross Rs 92,174, deductions Rs 200). You can download it from the Payslips screen.  
> <sub>`payslip_status` · new · hr_service · HR GET /api/v1/payslips/me/2026-09</sub>


## DLG-06 (employee)

> **User:** hi  
> **Bot:** Hello! I am the Zenith Nova HR assistant. Ask me about leave, payslips, attendance or policies.  
> <sub>`greet` · shortcut · template · no data call</sub>

> **User:** what can you do  
> **Bot:** I am an AI assistant for Zenith Nova HR. I can answer policy questions and look up your own HR data.  
> <sub>`chitchat` · new · template · no data call</sub>

> **User:** work from home policy  
> **Bot:** Hybrid, about three office days a week for most roles. Some roles are fully remote.  
> <sub>`wfh_policy` · new · faq:FAQ-21 · no data call</sub>


## DLG-07 (hr)

> **User:** who is at risk of leaving in Sales  
> **Bot:** 4 of 45 employees in Sales (9%) are in the high-risk band (company: 10%). Top drivers: low engagement score, tenure in a higher-risk window and total years of experience. Predictions support HR; they do not decide. (Kit sample model attrition-logreg-baseline-0.1, scores as of 30 September 2026.)  
> <sub>`attrition_risk_query` · new · ai_service · AI attrition risk D04</sub>

> **User:** and in Engineering?  
> **Bot:** 12 of 166 employees in Engineering (7%) are in the high-risk band (company: 10%). Top drivers: low engagement score, total years of experience and tenure in a higher-risk window. Predictions support HR; they do not decide. (Kit sample model attrition-logreg-baseline-0.1, scores as of 30 September 2026.)  
> <sub>`attrition_risk_query` · follow-up · ai_service · AI attrition risk D01</sub>

> **User:** why is it high  
> **Bot:** Among the 12 high-risk employees in Engineering, the most common reasons are low engagement score (8 of 12), total years of experience (6 of 12) and tenure in a higher-risk window (6 of 12). Note: at 7%, Engineering is actually below the company's 10%. Predictions support HR; they do not decide. (Kit sample model attrition-logreg-baseline-0.1, scores as of 30 September 2026.)  
> <sub>`attrition_risk_query` · follow-up · ai_service · AI attrition risk D01</sub>


## DLG-08 (hr)

> **User:** any unusual payroll this month  
> **Bot:** The October 2026 payroll has not been run yet, so here is the latest run, September 2026. 10 of 444 payslips were flagged for September 2026. Top reason: unusual combination of pay ratios versus all other payslips (7 payslips). Money to check: Rs 30,23,901. Say "show details" for the top 5.  
> <sub>`payroll_flags` · new · ai_service · AI payroll flags 2026-10, AI payroll flags 2026-09</sub>

> **User:** show details  
> **Bot:** Top 5 of 10 flags for September 2026, by money at risk:  
> 1) PI-007199 (EMP-0590): Gross pay of Rs 12,86,250 is 10 times what fixed pay, overtime and bonus add up to (Rs 1,28,625). Money at risk Rs 11,57,625.  
> 2) PI-007098 (EMP-0423): A sales incentive of Rs 4,28,085 makes gross pay Rs 7,23,316, 2.4 times fixed pay for the days paid; please confirm it was approved. Money at risk Rs 4,28,085.  
> 3) PI-007118 (EMP-0457): A sales incentive of Rs 2,59,241 makes gross pay Rs 4,63,851, 2.3 times fixed pay for the days paid; please confirm it was approved. Money at risk Rs 2,59,241.  
> 4) PI-006906 (EMP-0026): A sales incentive of Rs 2,45,530 makes gross pay Rs 4,15,447, 2.4 times fixed pay for the days paid; please confirm it was approved. Money at risk Rs 2,45,530.  
> 5) PI-007112 (EMP-0445): A sales incentive of Rs 2,05,993 makes gross pay Rs 4,14,399, 2.0 times fixed pay for the days paid; please confirm it was approved. Money at risk Rs 2,05,993.  
> <sub>`payroll_flags` · follow-up · ai_service · AI payroll flags 2026-09</sub>


## DLG-09 (hr)

> **User:** suggest a salary band for Data Analyst  
> **Bot:** Suggested band for Data Analyst (Data & AI, level 2): Rs 6,80,000 to Rs 11,05,000 a year (midpoint Rs 8,50,000). This is guidance, not a decision. (From the 2026 pay-band table; the live API answers with the CX-15 pay-band model.)  
> <sub>`salary_band_query` · new · ai_service · AI salary band Data Analyst</sub>

> **User:** what about Software Engineer  
> **Bot:** Suggested band for Software Engineer (Engineering, level 2): Rs 7,20,000 to Rs 11,70,000 a year (midpoint Rs 9,00,000). This is guidance, not a decision. There are 2 bands at this level; this is the most common one. (From the 2026 pay-band table; the live API answers with the CX-15 pay-band model.)  
> <sub>`salary_band_query` · follow-up · ai_service · AI salary band Software Engineer</sub>


## DLG-10 (hr)

> **User:** forecast headcount for next quarter  
> **Bot:** Forecast headcount for the whole company at the end of March 2027: about 440 (80% range 427 to 453). Month by month: Jan 2027 436, Feb 2027 440, Mar 2027 440. (Kit sample forecast trend-seasonal-baseline-0.1, trained through September 2026.)  
> <sub>`headcount_forecast` · new · ai_service · AI headcount forecast ALL</sub>

> **User:** for Support only  
> **Bot:** Forecast headcount for Customer Support at the end of March 2027: about 56 (80% range 50 to 62). Month by month: Jan 2027 56, Feb 2027 56, Mar 2027 56. (Kit sample forecast trend-seasonal-baseline-0.1, trained through September 2026.)  
> <sub>`headcount_forecast` · follow-up · ai_service · AI headcount forecast D06</sub>


## DLG-11 (hr)

> **User:** score this resume for Data Analyst  
> **Bot:** I understood: score a resume for Data Analyst. The chat cannot read a resume, but the screener can: HR and Admin paste it into POST /v1/resumes/rank (or the console's screener) and get the score with the skills found and missing.  
> <sub>`resume_score_request` · new · not_available_yet · no data call</sub>

> **User:** thanks  
> **Bot:** You are welcome!  
> <sub>`thanks` · shortcut · template · no data call</sub>


## DLG-12 (employee)

> **User:** tell me a joke  
> **Bot:** I can help with HR topics such as leave, payslips, attendance and policies.  
> <sub>`out_of_scope` · new · template · no data call</sub>

> **User:** help  
> **Bot:** Try: "leave balance", "payslip for March", "who is my manager", "work from home policy".  
> <sub>`help` · shortcut · template · no data call</sub>
