# CX-11 · Misranking analysis

## Five misranks explained

| resume_id | job | kind | human | our place | shortlist size | score | what went wrong | evidence | what would fix it |
|---|---|---|---|---|---|---|---|---|---|
| RES-0012 | J09 | strong, ranked too low | 5 | 19 | 14 | 33.2 | No SKILLS section: the text says 'Generated 26 qualified leads every month', not 'Lead Generation' | The reviewer credits 4 of 5 must-haves from the full skills list; the text names only 2. A keyword matcher needs the skill's name. | Flag resumes with few skills found for a person to read; match experience bullets to skills (leads -> Lead Generation). |
| RES-0090 | J02 | strong, ranked too low | 4 | 6 | 3 | 27.6 | No SKILLS section: only 1 of 5 must-haves is named in the text | The reviewer saw Python, REST APIs and Docker in the skills list; the resume text never lists them, so 7.9 years of experience score 28/100. | Same as above. This is the one shortlisted person missing from a top 5 (J02: 2 of 3). |
| RES-0129 | J02 | weaker, ranked too high | 3 | 3 | 3 | 61.0 | Nice-to-have skills made up for 2 missing must-haves | 3 of 5 must-haves (no System Design, no REST APIs) but 4 nice-to-haves = 16 points; the human calls missing must-haves a 'Partial match'. | Count nice-to-haves only once at least 4 of 5 must-haves are there. |
| RES-0107 | J10 | weaker, ranked too high | 3 | 11 | 11 | 65.2 | 0.7 years against a 2-year minimum; years are not scored | 4 of 5 must-haves (the reviewer counted 3; Email Campaigns is named only in the bullet 'Ran email campaigns') and 2 nice-to-haves score 65/100. The human marks it 'Partial', most likely for experience too, though RES-0027 with 1.4 years was shortlisted for the same job. | Keep years out of the points (see the think-for-yourself section) but show 'below the minimum' next to the score, as the ranker already does. |
| RES-0182 | J03 | strong, ranked too low | 4 | 13 | 12 | 54.6 | A dead heat: 54.6 vs 54.7 for RES-0101, a 'Partial match' | Both have 4 of 5 must-haves (no Statistics) and Power BI. RES-0101 earns Power BI from a certification the reviewer did not count. 0.1 points decide the order. | Show the recruiter scores as bands, not a hard cut-off; small gaps are not meaningful. |

## All 16 resumes on the wrong side of the shortlist line

| job | resume_id | human | our place | shortlist size | kind | score | must-have found | missing | nice | years | min years | layout | reviewer must-have coverage |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| J02 | RES-0090 | 4 | 6 | 3 | strong, ranked too low | 27.6 | 1 of 5 | Python, System Design, REST APIs, PostgreSQL | 1 | 7.9 | 6 | Missing sections | 0.6 |
| J03 | RES-0182 | 4 | 13 | 12 | strong, ranked too low | 54.6 | 4 of 5 | Statistics | 1 | 2.9 | 2 | Two-column | 0.8 |
| J04 | RES-0130 | 4 | 23 | 16 | strong, ranked too low | 34 | 2 of 5 | Python, scikit-learn, SQL | 0 | 6.9 | 3 | Missing sections | 1 |
| J08 | RES-0061 | 4 | 10 | 9 | strong, ranked too low | 60 | 4 of 5 | Bank Reconciliation | 1 | 3.7 | 2 | Two-column | 0.8 |
| J08 | RES-0060 | 4 | 13 | 9 | strong, ranked too low | 50.4 | 4 of 5 | MS Excel | 0 | 2 | 2 | Clean | 0.8 |
| J09 | RES-0055 | 4 | 17 | 14 | strong, ranked too low | 49.9 | 4 of 5 | Presentation Skills | 0 | 3.8 | 3 | Two-column | 0.6 |
| J09 | RES-0012 | 5 | 19 | 14 | strong, ranked too low | 33.2 | 2 of 5 | CRM, Lead Generation, Presentation Skills | 1 | 3.7 | 3 | Missing sections | 0.8 |
| J10 | RES-0027 | 4 | 12 | 11 | strong, ranked too low | 64.9 | 4 of 5 | Social Media Marketing | 1 | 1.4 | 2 | Clean | 0.8 |
| J02 | RES-0129 | 3 | 3 | 3 | weaker, ranked too high | 61 | 3 of 5 | System Design, REST APIs | 4 | 6.1 | 6 | Clean | 0.6 |
| J03 | RES-0101 | 3 | 11 | 12 | weaker, ranked too high | 54.7 | 4 of 5 | Statistics | 1 | 3.9 | 2 | All-caps | 0.8 |
| J04 | RES-0009 | 3 | 14 | 16 | weaker, ranked too high | 58.8 | 3 of 5 | Machine Learning, scikit-learn | 4 | 3.8 | 3 | Clean | 0.6 |
| J08 | RES-0103 | 3 | 7 | 9 | weaker, ranked too high | 69.4 | 5 of 5 |  | 1 | 2.7 | 2 | Tables | 0.4 |
| J08 | RES-0087 | 3 | 8 | 9 | weaker, ranked too high | 67 | 5 of 5 |  | 1 | 1.2 | 2 | Clean | 0.6 |
| J09 | RES-0065 | 3 | 13 | 14 | weaker, ranked too high | 53.5 | 4 of 5 | B2B Sales | 0 | 2.4 | 3 | All-caps | 0.8 |
| J09 | RES-0100 | 3 | 14 | 14 | weaker, ranked too high | 51 | 3 of 5 | CRM, Lead Generation | 1 | 2.6 | 3 | Clean | 0.6 |
| J10 | RES-0107 | 3 | 11 | 11 | weaker, ranked too high | 65.2 | 4 of 5 | Content Marketing | 2 | 0.7 | 2 | Two-column | 0.6 |
