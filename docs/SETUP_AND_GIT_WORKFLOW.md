# Setup & Git workflow (CX-01, Day 1)

Follow these steps once, top to bottom. Commands work in **PowerShell (Windows)** and **Terminal (macOS/Linux)** unless marked.

---

## 1. Install the tools (one time)
| Tool | Check it works |
|---|---|
| Python 3.11+ (you have **3.13**: fine, every library here has 3.13 wheels) | `python --version` (Windows may need `py -3.13 --version`) |
| Git | `git --version` |
| VS Code + the *Python* and *Jupyter* extensions | open VS Code |
| A GitHub account | github.com |

Tell Git who you are (one time):
```bash
git config --global user.name  "Your Name"
git config --global user.email "you@example.com"
git config --global init.defaultBranch main
```

## 2. Put the project folder in place
1. Unzip `cortexhr.zip` somewhere simple, for example `C:\Projects\cortexhr` or `~/Projects/cortexhr`.
2. Keep `04_Validation_Vault/` **outside** the repo (for example `C:\Projects\04_Validation_Vault`). If you put it inside, `.gitignore` keeps it out of Git anyway.
3. `cd` into the folder: `cd C:\Projects\cortexhr`

## 3. Virtual environment and libraries
```bash
python -m venv .venv                 # Windows with several Pythons: py -3.13 -m venv .venv
# Activate it (you will see "(.venv)" at the start of the prompt):
#   Windows PowerShell : .venv\Scripts\Activate.ps1
#   Windows cmd        : .venv\Scripts\activate.bat
#   macOS / Linux      : source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt      # 3-5 minutes the first time
pytest                               # expect: 25 passed
```
> **PowerShell says "running scripts is disabled"?** Run once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, then activate again.

**Why a virtual environment?** Each project gets its own private set of library versions, so CortexHR cannot break another project and vice versa. The `.venv/` folder is never committed (see `.gitignore`).

## 4. Run the audit on your machine
```bash
jupyter lab
```
Open `notebooks/01_data_audit.ipynb` and choose **Run ▸ Restart Kernel and Run All Cells**. It takes about 15 seconds and rewrites everything in `reports/`. Read every cell and its output. You must be able to explain each one in your demo (see section 8).

## 5. Create the private GitHub repository
On github.com: **New repository** → name `cortexhr` → **Private** → do **not** add a README, .gitignore or license (the folder already has them) → **Create**.

## 6. Commits: first the kit on `main`, then the task on its own branch
```bash
git init
git status                            # 04_Validation_Vault and .venv must NOT be listed

# Commit 1 (main): the kit material only
git add .gitignore .gitattributes requirements.txt cortexhr_helpers.py 03_Data api_skeleton mock_services notebooks/02_baselines.ipynb docs/templates .github
git commit -m "chore: add kit data, starter code and Python 3.13 requirements"

git remote add origin https://github.com/alishamxhad-netizen/cortexhr.git
git push -u origin main               # a browser login window may open the first time

# One branch per task
git switch -c cx-01-data-audit

git add cortexhr/__init__.py cortexhr/paths.py cortexhr/audit.py pytest.ini tests/test_audit.py
git commit -m "feat(audit): add reusable data-audit and leakage checks with tests"

git add cortexhr/cleaning.py tests/test_cleaning.py
git commit -m "feat(cleaning): add clean_attrition and validate_clean (CX-01 level-up)"

git add notebooks/01_data_audit.ipynb
git commit -m "feat(cx-01): complete attrition data audit notebook"

git add reports/CX-01_audit_report.md reports/cx01_audit_table.* reports/cx01_leakage_proof.csv reports/cx01_single_column_auc.csv reports/figures
git commit -m "docs(cx-01): add audit report, 21-row audit table and evidence charts"

git add reports/cx01_vault_comparison.csv
git commit -m "docs(cx-01): compare audit with answer key after finishing (98/98)"

git add README.md CHANGELOG.md DAILY_LOG.md docs/SETUP_AND_GIT_WORKFLOW.md docs/pull_requests/CX-01.md
git commit -m "docs: add README, changelog, daily log and PR notes for CX-01"

git status                            # should say "nothing to commit, working tree clean"
git log --oneline                     # 7 small, clear commits
git push -u origin cx-01-data-audit
```
**Good commit messages** say *what* changed in the imperative ("add", "fix", "remove"). The prefix tells the kind: `feat` = new capability, `fix` = bug fix, `docs` = documentation, `chore` = housekeeping, `test` = tests only.

## 7. Pull request you review yourself
1. On GitHub click **Compare & pull request** (base `main` ← compare `cx-01-data-audit`).
2. Title: `CX-01: Data audit & leakage hunt`. The description box is pre-filled from `.github/PULL_REQUEST_TEMPLATE.md`. Replace it with the text of `docs/pull_requests/CX-01.md`.
3. **Create pull request**, then open the **Files changed** tab and review every file as if a colleague wrote it. Leave at least one review comment (for example on `LEAKAGE_COLUMNS`: "why voluntary_left_within_12m is here").
4. **Merge pull request** → **Delete branch**.
5. Back on your computer:
   ```bash
   git switch main
   git pull
   ```
6. The repo is private, so for "your repository link works" add your reviewer under **Settings ▸ Collaborators**.

Every later task follows the same loop: `git switch main && git pull` → `git switch -c cx-02-feature-pipeline` → small commits → push → PR → review → merge.

## 8. Be ready to explain (demo questions)
| Question | Your answer in one breath |
|---|---|
| What is one row? | One employee measured on one observation date. The target says whether they left within the next 12 months. |
| Why is 85% accuracy useless? | 85% stay, so "always stays" is 85% accurate and catches zero leavers, the only people HR cares about. Use recall, precision, PR-AUC and ROC-AUC. |
| What is leakage? | A column only known after the outcome (exit date, exit reason ...). It makes a model look perfect in testing and useless in real life, because for active employees it is always blank. |
| How did you *prove* it? | A model that sees only that one column scored ROC-AUC 0.96-1.00 under 5-fold cross-validation. The whole honest model only reaches about 0.71. And adding one exit column lifts logistic regression from 0.71 to 1.00. |
| Why did `df.duplicated()` say 0? | The 6 copies got new `row_id`s. Comparing all columns *except* `row_id` finds them. Duplicates inflate CV because a test row's twin sits in training. |
| How do you know the big salaries are typos? | Pay is about 10x peers but `comp_ratio` (pay ÷ role midpoint) is normal. Both cannot be true, so pay has an extra digit. |
| Why doesn't `clean_attrition` fill blanks with the median? | A median computed on all rows includes the test rows, which is a small leak. Fixed rules go in cleaning; medians go in the pipeline, fitted on training folds only. |
| Why keep EMP-0313 (20% attendance)? | Three columns agree (low attendance, low hours, 51 paid leave days). It looks like real long leave, not an error. Deleting real extremes hides real behaviour. |
| What did the answer key show? | 98/98 planted problems found. I also found one extra leakage column and three unplanted issues. What nearly slipped: the hidden duplicates and the old city names (Bangalore, Madras). |

## 9. Evidence for your report
* Screenshot of the audit table: `reports/figures/cx01_audit_table.png` (or open `reports/cx01_audit_table.html` in a browser and take your own).
* Class balance chart: `reports/figures/cx01_class_balance.png`.
* Repository link: `https://github.com/alishamxhad-netizen/cortexhr`.
