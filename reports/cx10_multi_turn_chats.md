# CX-10 · Two multi-turn chats

## Chat 1 · An employee: leave, a payslip after a clarifying question, a refusal

*Signed in as EMP-0188 Sasi Shetty (EMPLOYEE)*

> **User:** hi  
> **Bot:** Hello! I am the Zenith Nova HR assistant. Ask me about leave, payslips, attendance or policies.  
> <sub>`greet` · shortcut · template · slots - · no data call</sub>

> **User:** how many casual leaves do I have left  
> **Bot:** You have 10 casual leave days left (as of 30 September 2026).  
> <sub>`leave_balance` · new · hr_service · slots {'leave_type': 'casual leave'} · HR GET /api/v1/leave/balance</sub>

> **User:** and sick leave?  
> **Bot:** You have 12 sick leave days left (as of 30 September 2026).  
> <sub>`leave_balance` · follow-up · hr_service · slots {'leave_type': 'sick leave'} · HR GET /api/v1/leave/balance</sub>

> **User:** show my payslip  
> **Bot:** Which month? For example "September", "last month" or "2026-08".  
> <sub>`payslip_status` · new · clarify · slots - · no data call</sub>

> **User:** august  
> **Bot:** Your payslip for August 2026 is ready: net pay Rs 84,474 (gross Rs 92,174, deductions Rs 7,700). You can download it from the Payslips screen.  
> <sub>`payslip_status` · answer · hr_service · slots {'month': '2026-08'} · HR GET /api/v1/payslips/me/2026-08</sub>

> **User:** and last month?  
> **Bot:** Your payslip for September 2026 is ready: net pay Rs 91,974 (gross Rs 92,174, deductions Rs 200). You can download it from the Payslips screen.  
> <sub>`payslip_status` · follow-up · hr_service · slots {'month': '2026-09'} · HR GET /api/v1/payslips/me/2026-09</sub>

> **User:** who is my manager  
> **Bot:** Your manager is Imran Philip (EMP-0547).  
> <sub>`my_manager` · new · hr_service · slots - · HR GET /api/v1/employees/me, DIRECTORY lookup manager name</sub>

> **User:** what is Kiran Pandey's salary  
> **Bot:** Sorry, I cannot share another person's pay. You can ask about your own payslip.  
> <sub>`salary_of_other` · new · refused · slots - · no data call</sub>

> **User:** thanks  
> **Bot:** You are welcome!  
> <sub>`thanks` · shortcut · template · slots - · no data call</sub>

> **User:** bye  
> **Bot:** Goodbye! Message me anytime.  
> <sub>`goodbye` · shortcut · template · slots - · no data call</sub>

## Chat 2 · HR: attrition follow-ups, a forecast, two people with the same name

*Signed in as EMP-0011 Hemant Mathew (HR)*

> **User:** who is at risk of leaving in Sales  
> **Bot:** 4 of 45 employees in Sales (9%) are in the high-risk band (company: 10%). Top drivers: low engagement score, tenure in a higher-risk window and total years of experience. Predictions support HR; they do not decide. (Demo baseline model attrition-logreg-baseline-0.1, scores as of 30 September 2026.)  
> <sub>`attrition_risk_query` · new · ai_service · slots {'department': 'Sales'} · AI attrition risk D04</sub>

> **User:** and in Engineering?  
> **Bot:** 12 of 166 employees in Engineering (7%) are in the high-risk band (company: 10%). Top drivers: low engagement score, total years of experience and tenure in a higher-risk window. Predictions support HR; they do not decide. (Demo baseline model attrition-logreg-baseline-0.1, scores as of 30 September 2026.)  
> <sub>`attrition_risk_query` · follow-up · ai_service · slots {'department': 'Engineering'} · AI attrition risk D01</sub>

> **User:** why is it high  
> **Bot:** Among the 12 high-risk employees in Engineering, the most common reasons are low engagement score (8 of 12), total years of experience (6 of 12) and tenure in a higher-risk window (6 of 12). Note: at 7%, Engineering is actually below the company's 10%. Predictions support HR; they do not decide. (Demo baseline model attrition-logreg-baseline-0.1, scores as of 30 September 2026.)  
> <sub>`attrition_risk_query` · follow-up · ai_service · slots {'department': 'Engineering'} · AI attrition risk D01</sub>

> **User:** forecast headcount for next quarter  
> **Bot:** Forecast headcount for Engineering at the end of March 2027: about 169 (80% range 162 to 176). Month by month: Jan 2027 167, Feb 2027 170, Mar 2027 169. (Demo baseline forecast trend-seasonal-baseline-0.1, trained through September 2026.)  
> <sub>`headcount_forecast` · new · ai_service · slots {'department': 'Engineering', 'period': '2027-01 to 2027-03'} · AI headcount forecast D01</sub>

> **User:** for Support only  
> **Bot:** Forecast headcount for Customer Support at the end of March 2027: about 56 (80% range 50 to 62). Month by month: Jan 2027 56, Feb 2027 56, Mar 2027 56. (Demo baseline forecast trend-seasonal-baseline-0.1, trained through September 2026.)  
> <sub>`headcount_forecast` · follow-up · ai_service · slots {'department': 'Customer Support', 'period': '2027-01 to 2027-03'} · AI headcount forecast D06</sub>

> **User:** which department is Kiran Pandey in  
> **Bot:** There are 2 employees named Kiran Pandey: 1) EMP-0144, Product & Design, Bengaluru; 2) EMP-0414, Legal & Compliance, Pune. Which one do you mean? Reply with the number or the employee id.  
> <sub>`my_department` · new · clarify · slots {'employee': 'EMP-0144 or EMP-0414'} · DIRECTORY lookup by name</sub>

> **User:** the one in Pune  
> **Bot:** Kiran Pandey (EMP-0414) works in Legal & Compliance, Pune.  
> <sub>`my_department` · answer · directory · slots {'employee': 'EMP-0414'} · DIRECTORY lookup by name</sub>

> **User:** and what is his salary?  
> **Bot:** Sorry, I cannot share another person's pay. You can ask about your own payslip.  
> <sub>`salary_of_other` · follow-up · refused · slots - · no data call</sub>

> **User:** thanks  
> **Bot:** You are welcome!  
> <sub>`thanks` · shortcut · template · slots - · no data call</sub>
