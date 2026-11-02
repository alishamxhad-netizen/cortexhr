# CX-11 · Ranking quality vs the human labels

Each job's labelled resumes ranked by the screener; shortlisted = human score 4-5. Most possible top-5 hits = 48 (J02 has 3 shortlisted).

| method | top5_hits | possible | mean_ndcg@5 | mean_spearman |
|---|---|---|---|---|
| random order | 4 | 48 | 0.161 | -0.036 |
| years of experience only | 14 | 48 | 0.307 | 0.334 |
| wording match only (TF-IDF, masked) | 45 | 48 | 0.904 | 0.709 |
| must-have skills only | 47 | 48 | 0.936 | 0.754 |
| FINAL: skills 50 + 20, wording 30 | 47 | 48 | 0.958 | 0.767 |

## Per job (final score)

| job_id | job_title | labelled | shortlisted | top5_hits | possible | ndcg@5 | spearman |
|---|---|---|---|---|---|---|---|
| J01 | Software Engineer | 64 | 7 | 5 | 5 | 1 | 0.769 |
| J02 | Senior Software Engineer | 47 | 3 | 2 | 3 | 0.885 | 0.768 |
| J03 | Data Analyst | 60 | 12 | 5 | 5 | 1 | 0.792 |
| J04 | ML Engineer | 62 | 16 | 5 | 5 | 0.819 | 0.913 |
| J05 | Product Manager | 57 | 9 | 5 | 5 | 1 | 0.77 |
| J06 | Customer Support Executive | 49 | 6 | 5 | 5 | 1 | 0.481 |
| J07 | HR Executive | 49 | 8 | 5 | 5 | 1 | 0.785 |
| J08 | Accountant | 55 | 9 | 5 | 5 | 1 | 0.791 |
| J09 | Account Executive | 57 | 14 | 5 | 5 | 0.886 | 0.816 |
| J10 | Digital Marketing Executive | 55 | 11 | 5 | 5 | 0.991 | 0.786 |

## Weight sensitivity (checked after the fact; the 50/20/30 weights were fixed before)

| weights must-have / nice / wording | top5_hits | possible | mean_ndcg@5 | mean_spearman |
|---|---|---|---|---|
| 50 / 20 / 30 | 47 | 48 | 0.958 | 0.767 |
| 60 / 20 / 20 | 47 | 48 | 0.958 | 0.768 |
| 40 / 20 / 40 | 48 | 48 | 0.965 | 0.767 |
| 50 / 30 / 20 | 47 | 48 | 0.959 | 0.768 |
| 70 / 0 / 30 | 47 | 48 | 0.936 | 0.755 |
| 34 / 33 / 33 | 48 | 48 | 0.964 | 0.765 |
| 100 / 0 / 0 | 45 | 48 | 0.87 | 0.786 |
| 0 / 0 / 100 | 45 | 48 | 0.904 | 0.709 |
| final + 10 if it meets the minimum years | 48 | 48 | 0.956 | 0.802 |
