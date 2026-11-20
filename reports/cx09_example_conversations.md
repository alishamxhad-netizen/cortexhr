# CX-09 · Three example conversations (POST /v1/chat)

### 1 · An employee asks about leave and tax (FAQ answers)
*user_role: EMPLOYEE*

> **User:** hi  
> **Bot:** Hello! I am the Zenith Nova HR assistant. Ask me about leave, payslips, attendance or policies.  
> <sub>`greet` · confidence 1.0 · template</sub>

> **User:** how many sick leaves do I get  
> **Bot:** 12 days per financial year. A medical certificate is needed beyond 2 days.  
> <sub>`hr_policy_leave` · confidence 1.0 · faq:FAQ-02</sub>

> **User:** can I carry forward earned leave  
> **Bot:** It accrues at 1.25 days per month and up to 30 days can be carried forward.  
> <sub>`hr_policy_leave` · confidence 0.683 · faq:FAQ-03</sub>

> **User:** when do I get form 16  
> **Bot:** After the financial year closes, usually by mid June.  
> <sub>`tax_declaration` · confidence 1.0 · faq:FAQ-17</sub>

> **User:** do we work on saturdays  
> **Bot:** No. Saturday and Sunday are weekly offs.  
> <sub>`working_hours` · confidence 0.897 · faq:FAQ-07</sub>

> **User:** thanks  
> **Bot:** You are welcome!  
> <sub>`thanks` · confidence 1.0 · template</sub>

> **User:** bye  
> **Bot:** Goodbye! Message me anytime.  
> <sub>`goodbye` · confidence 1.0 · template</sub>

### 2 · Privacy and permissions (refusals, typos)
*user_role: EMPLOYEE*

> **User:** hello  
> **Bot:** Hello! I am the Zenith Nova HR assistant. Ask me about leave, payslips, attendance or policies.  
> <sub>`greet` · confidence 1.0 · template</sub>

> **User:** what is my leave baalnce  
> **Bot:** Please sign in first: I can only look up your leave balance for a signed-in employee.  
> <sub>`leave_balance` · confidence 0.979 · login_required</sub>

> **User:** how much does my cloleague earn  
> **Bot:** Sorry, I cannot share another person's pay. You can ask about your own payslip.  
> <sub>`salary_of_other` · confidence 0.961 · refused</sub>

> **User:** show high risk employees in Operations  
> **Bot:** Please sign in first: I can only look up attrition risk for a signed-in employee.  
> <sub>`attrition_risk_query` · confidence 0.961 · login_required</sub>

> **User:** ok thanks  
> **Bot:** You are welcome!  
> <sub>`thanks` · confidence 0.955 · template</sub>

### 3 · When the bot is not sure (fallback, then a rephrase)
*user_role: EMPLOYEE*

> **User:** can u sort out the money thing  
> **Bot:** Sorry, I am not sure I understood that. Could you say it another way? For anything urgent, write to HR at hr@znova-demo.example (payroll questions: payroll@znova-demo.example).  
> <sub>`fallback` · confidence 0.084 · fallback</sub>

> **User:** when is salary paid  
> **Bot:** On the first working day of the following month.  
> <sub>`payslip_date` · confidence 1.0 · faq:FAQ-09</sub>

> **User:** what is the dress code  
> **Bot:** Business casual; smart casual on Fridays.  
> <sub>`hr_faq` · confidence 1.0 · faq:FAQ-29</sub>

> **User:** will it rain tomorrow  
> **Bot:** Sorry, I am not sure I understood that. Could you say it another way? For anything urgent, write to HR at hr@znova-demo.example (payroll questions: payroll@znova-demo.example).  
> <sub>`fallback` · confidence 0.116 · fallback</sub>

> **User:** bye  
> **Bot:** Goodbye! Message me anytime.  
> <sub>`goodbye` · confidence 1.0 · template</sub>
