# evaluation

notebooks for the results section (section 4) of the thesis on risklens. they call the real engine
modules in `backend/app/services/risk`, so results come from the same code as the app.
no gcp, gnews or vertex access is needed to run the notebooks.

## run
```
python3.12 -m venv evaluation/venv_eval && source evaluation/venv_eval/bin/activate
pip install -r evaluation/requirements-eval.txt
jupyter notebook evaluation/
```
in vs code: open a notebook, `Select Kernel` > `Python Environments` > enter the path `evaluation/venv_eval/bin/python`.
run from the repo root. notebooks run top to bottom, seeds are fixed (`config.py`).

## layout
- `config.py` all frozen choices
- `helpers.py` tests, benchmarks and metrics (added in step 3)
- `01_sq1_anomaly`, `02_sq2_var_backtest`, `03_sq3_sentiment`, `04_sq4_survey`, `05_sq4_accuracy` notebooks (added step by step)
- `inputs/` small committed inputs for sq3 and sq4 (no headline text)
- `results/` charts (png, 300 dpi) and tables (csv), `INDEX.md` maps them to the thesis
- `data/` downloaded prices, gitignored
- `maintainer/` scripts that need the author's gcp, gnews, gemini or deployed api. notebooks never call them

## sq3: finbert sentiment against human labels (notebook 03)
`03_sq3_sentiment.ipynb` compares the class that finbert gives to 200 news headlines with labels from a human. the 200 headlines were drawn at random (seed in `config.py`) from the headlines stored by the app, one per distinct title. the author labeled all 200 and a second rater labeled the first 100.

the notebook calculates accuracy, precision, recall and f1 per class, macro f1 with a bootstrap interval, the confusion matrix, a majority class baseline, cohen's kappa between the two raters, and an error analysis by category and ticker. it also compares accuracy and macro f1 with the numbers published for finbert (Araci, 2019, Table 2), which are in `SQ3_PUBLISHED` in `config.py`.

to run it, follow the steps in "run" above, open `03_sq3_sentiment.ipynb` and click run all. it takes a few seconds. it needs no model, no cloud access and no headline text. it reads three small files from `inputs/`:
- `sq3_labels.csv`: id, the author's label, and the second rater's label (ids 1 to 100 only)
- `sq3_finbert.csv`: id and the three finbert class probabilities
- `sq3_sample.csv`: id, ticker, category, source, publication date and a sha1 hash of the url (no titles)

the model is `ProsusAI/finbert`, revision `0bc2ac10dda6929bcb1f77ccc43c7ec5c424f031`, run with torch 2.14.1 and transformers 5.19.0 through the scoring code of the app.

the headline text is not published. so the labels and the finbert scores can be checked and recalculated, but the headlines cannot be read. the scripts in `maintainer/` that need the titles can only be run by the author:
- `make_sq3_sample.py` draws the sample from the stored headlines and writes the labeling sheets
- `import_sq3_labels.py` checks the filled labeling sheets and writes `inputs/sq3_labels.csv`
- `run_sq3_finbert.py` runs finbert on the sample (needs the environment of the app, with torch and transformers)
- `export_sq3_errors.py` writes a private list of the headlines where finbert and the author disagree

## sq4: survey and report accuracy (notebooks 04 and 05)
`04_sq4_survey.ipynb` summarises the google form answers of the people who saw the results screen and the written report: counts for the two background questions, mean, median and share who agreed (with a wilson interval) for each statement, the paired difference between report and results screen, the same tables by group (how long investing, how often looking), and two charts. it is descriptive only, with no significance tests. it reads `inputs/sq4_survey.csv` (a timestamp column and the questions). the notebook never loads the timestamp.

`05_sq4_accuracy.ipynb` measures how accurate the written reports are. the author read the first `SQ4_MANUAL_PER_PORTFOLIO` reports of each portfolio in `SQ4_PORTFOLIOS` one sentence at a time (a recommendation counts as one sentence) and gave each sentence a label (correct, incorrect, unsupported or not a claim) and a type (single or combined). the notebook calculates the share of each label with a wilson interval, overall, by type and by portfolio, lists every sentence that was not correct, and reports how often the app's own number check rejected a draft, the length of the reports and how much news was available for the assets. it is descriptive, the groups are small and the results only describe this sample.

to run either notebook, follow the steps in "run" above, open it and click run all. it takes a few seconds and needs no cloud access. notebook 05 reads these files from `inputs/`:
- `sq4_labels.csv`: for each reviewed sentence the portfolio, run, section, sentence number, the sentence, its type, its label and an optional note
- `sq4_reports/run_log.csv`: one row for every call to `/risk/report`, failed calls included, with the number of attempts and the issues of rejected drafts
- `sq4_reports/<slug>_request.json`: the frozen request (risk, anomalies and sentiment results) that all reports of a portfolio were written from (top headlines removed, see below)
- `sq4_reports/<slug>_run1.json` .. `_run5.json`: the reports written from that request (report, markdown, fact sheet and meta)
- `sq4_review_sheet_labeled.xlsx`: the filled review sheet that `sq4_labels.csv` was imported from. it also holds the rules, the fact sheets and the number helper

the request files hold the portfolio and the risk, anomaly and sentiment results that the reports were written from. the lists of top headlines in the sentiment results (top_positive and top_negative: title, source, url, date and score of each headline) were removed from the saved files after the reports were made, so the repo holds no headline text. the app's report code ignores these lists, so the fact sheet built from a request is the same with and without them (checked for all five portfolios, and equal to the fact sheet stored in each report file). the notebooks use only the status and the number of headlines.

the scripts in `maintainer/`:
- `run_sq4_reports.py` writes the reports. for each portfolio it runs the three analyses once on the deployed api, saves the request, and posts it to `/risk/report` until there are `SQ4_RUNS_PER_PORTFOLIO` reports (a failed call is replaced, at most 10 calls per portfolio). it is a dry run unless `--run` is given. `--run` needs a gcloud login and calls the deployed api, which uses gnews and gemini
- `make_sq4_review_sheet.py` builds the review sheet (`maintainer/sq4_review_sheet.xlsx`) from the reports to read: one row per sentence, a rules tab and a tab with the fact sheet of each portfolio. it only reads local files
- `import_sq4_labels.py` checks the filled sheet (same sentences, valid labels and types) and writes `inputs/sq4_labels.csv`. it only reads local files
