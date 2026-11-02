# API notes

Ideas for endpoints that are designed but not built yet. Each one lists its inputs, its outputs and what it must never accept.

## Resume ranking (idea from CX-11; to be built with the unified API in CX-17)

`POST /v1/resumes/rank` ranks the resumes for one job. It is a shortlist aid for a recruiter: every candidate decision is made by a person.

### Input
```json
{
  "job": {"job_id": "J04"},
  "resumes": [
    {"resume_id": "RES-0001", "text": "...the resume as plain text..."},
    {"resume_id": "RES-0002", "text": "..."}
  ],
  "top_k": 10
}
```
| Field | Rule |
|---|---|
| `job` | either `{"job_id": "J01"}` from `job_descriptions`, or a full job: `title`, `required_skills` (1-10), `nice_to_have_skills` (0-10), `min_experience_years`, `description_text` |
| `resumes` | 1 to 500 resumes; `resume_id` unique; `text` 50 to 20,000 characters (a PDF/DOCX is converted to text before the call) |
| `top_k` | 1 to 100, default 10 |
| **never accepted** | `name`, `gender`, `age`, `date_of_birth`, `photo`, `college`, `college_tier`, `city`, `current_company`: the request schema forbids extra fields (422), and the text is masked on the server before scoring (`resumes.mask_personal`) |

### Output
(the first result is the real score of RES-0001 for J04 from `ResumeRanker`)
```json
{
  "job_id": "J04",
  "model_version": "resume-rank-1.0",
  "ranked": [
    {"rank": 1, "resume_id": "RES-0001", "score": 81.9,
     "points": {"required": 50.0, "nice": 12.0, "text": 19.9},
     "required_found": ["Python", "Machine Learning", "scikit-learn", "SQL", "Model Deployment"],
     "required_missing": [],
     "nice_found": ["TensorFlow", "PyTorch", "MLOps"],
     "years_found": 4.8, "meets_min_years": true,
     "explanation": "82/100: 5 of 5 must-have skills = 50 points; 3 nice-to-have = 12; wording match = 20. Not scored: 4.8 years, meets the 3-year minimum."}
  ],
  "scored": 2,
  "features_used": ["required skills found", "nice-to-have skills found", "TF-IDF wording match of the masked resume"],
  "features_never_used": ["name", "email", "city", "employer", "college tier", "gender", "age"],
  "note": "A shortlist aid. Small score differences are not meaningful (CX-11: a 0.1-point gap split a Strong and a Partial match); a person reviews every candidate."
}
```

### Errors and limits
| Case | Answer |
|---|---|
| Bad input (unknown job, empty text, extra field such as `gender`) | 422 naming each problem, as the other endpoints do |
| More than 500 resumes or more than 2 MB | 422 / 413 |
| A resume with no skills section | still scored, plus `"warning": "few skills found; check the resume by hand"` (CX-11 misranks show these are under-ranked) |

### Why these choices
- **Text in, not a parsed profile:** the server masks the text itself, so a caller cannot slip a protected field into the score.
- **Points, not just a rank:** a recruiter can check the arithmetic and the missing skills.
- **Years shown but not scored:** more years mostly rewards age and penalises career breaks (CX-11 report).
- **Every response carries `model_version`,** like the anomaly service, so a ranking can be traced to the exact model.
- The chatbot already understands *"score this resume for Data Analyst"* (`resume_score_request`); once built, `hr_services.AIServices` can call this endpoint.
