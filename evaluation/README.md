# 🔬 RiskLens evaluation

The notebooks behind the results section (section 4) of my thesis on [RiskLens](../readme.md). They call the **real engine modules** in `backend/app/services/risk`, so the numbers come from the same code as the app.

No GCP, GNews or Vertex access is needed to run them.

## What is tested

| Question | Notebook | In short |
|---|---|---|
| **SQ1** Anomalies | `01_sq1_anomaly` | Does the Isolation Forest flag trouble earlier than a plain volatility threshold, on 5 historical market events? |
| **SQ2** VaR | `02_sq2_var_backtest` | Do the GARCH + Monte Carlo VaR/CVaR forecasts hold up in a backtest (Kupiec, independence, conditional coverage) on 3 portfolios and horizons from 1 to 90 days? |
| **SQ3** Sentiment | `03_sq3_sentiment` | How well does FinBERT agree with human labels on 200 real news headlines? |
| **SQ4** Reports | `04_sq4_survey`, `05_sq4_accuracy` | Do readers find the written report clearer than the results screen, and how many of its sentences are correct? |

## Run it

From the repo root:

```bash
python3.12 -m venv evaluation/venv_eval && source evaluation/venv_eval/bin/activate
pip install -r evaluation/requirements-eval.txt
jupyter notebook evaluation/
```

In VS Code: open a notebook, **Select Kernel** > **Python Environments** and enter `evaluation/venv_eval/bin/python`.

Notebooks run top to bottom and take a few seconds. Seeds and every other frozen choice live in `config.py`, so reruns give the same numbers.

## Layout

```
evaluation/
  config.py        all frozen choices (seed, dates, tickers, portfolios, events)
  helpers.py       tests, benchmarks and metrics
  01..05_*.ipynb   the notebooks
  inputs/          small committed inputs for SQ3 and SQ4 (no headline text)
  results/         charts (png, 300 dpi) and tables (csv)
  data/            downloaded prices, gitignored
  maintainer/      scripts that need the author's cloud access
```

[`results/INDEX.md`](results/INDEX.md) maps every file to the table or figure in the thesis.

---

## SQ3: FinBERT against human labels

`03_sq3_sentiment.ipynb` compares FinBERT's class for **200 news headlines** with human labels. The headlines were drawn at random (seed in `config.py`) from those stored by the app, one per distinct title. I labelled all 200, and a second rater labelled the first 100.

It calculates:
- accuracy, precision, recall and F1 per class
- macro F1 with a bootstrap interval, and the confusion matrix
- a majority-class baseline
- Cohen's kappa between the two raters
- error analysis by category and ticker
- a comparison with the numbers published for FinBERT (Araci, 2019, Table 2), kept in `SQ3_PUBLISHED` in `config.py`

**Inputs** (in `inputs/`):

| File | Holds |
|---|---|
| `sq3_labels.csv` | id, my label, second rater's label (ids 1 to 100 only) |
| `sq3_finbert.csv` | id and the three FinBERT class probabilities |
| `sq3_sample.csv` | id, ticker, category, source, date and a SHA-1 hash of the url (no titles) |

Model: `ProsusAI/finbert`, revision `0bc2ac10dda6929bcb1f77ccc43c7ec5c424f031`, with torch 2.14.1 and transformers 5.19.0, run through the app's scoring code.

> 💡 **Headline text is not published.** You can check and recalculate the labels and scores, but not read the headlines. The scripts in `maintainer/` that need the titles can only be run by me.

---

## SQ4: survey and report accuracy

### Notebook 04: the survey

Summarises the Google Form answers of people who saw the results screen and the written report: counts for the two background questions (how long investing, how often looking), mean, median and share who agreed (with a Wilson interval) per statement, the paired difference between report and results screen, the same by group, and two charts. It is descriptive only, with no significance tests.

Reads `inputs/sq4_survey.csv`. The timestamp column is never loaded.

### Notebook 05: how accurate are the reports?

I read the first `SQ4_MANUAL_PER_PORTFOLIO` reports of each portfolio in `SQ4_PORTFOLIOS`, one sentence at a time (a recommendation counts as one sentence). Each sentence got a **label** (correct, incorrect, unsupported, not a claim) and a **type** (single or combined).

The notebook reports the share of each label with a Wilson interval (overall, by type, by portfolio), lists every sentence that was not correct, and shows how often the app's own number check rejected a draft, how long the reports are and how much news was available. Groups are small, so results only describe this sample.

**Inputs** (in `inputs/`):

| File | Holds |
|---|---|
| `sq4_labels.csv` | per reviewed sentence: portfolio, run, section, number, text, type, label, optional note |
| `sq4_reports/run_log.csv` | one row per call to `/risk/report`, failures included, with attempts and issues of rejected drafts |
| `sq4_reports/<slug>_request.json` | the frozen request all reports of a portfolio were written from |
| `sq4_reports/<slug>_run1.json` .. `_run5.json` | the reports (report, markdown, fact sheet, meta) |
| `sq4_review_sheet_labeled.xlsx` | the filled review sheet, with the rules, fact sheets and number helper |

The top-headline lists (`top_positive`, `top_negative`) were removed from the saved request files after the reports were made, so the repo holds no headline text. The app's report code ignores those lists, so the fact sheet is identical with and without them (checked for all five portfolios).

---

## Maintainer scripts

These need my GCP, GNews or Gemini access, and the notebooks never call them.

| Script | Does |
|---|---|
| `make_sq3_sample.py` | Draws the SQ3 sample from stored headlines and writes the labelling sheets |
| `import_sq3_labels.py` | Validates the filled sheets and writes `inputs/sq3_labels.csv` |
| `run_sq3_finbert.py` | Runs FinBERT on the sample (needs the app environment with torch and transformers) |
| `export_sq3_errors.py` | Writes a private list of headlines where FinBERT and I disagree |
| `run_sq4_reports.py` | Generates the reports on the deployed API. Dry run unless `--run` is given, which needs a gcloud login and uses GNews and Gemini. |
| `make_sq4_review_sheet.py` | Builds the review sheet: one row per sentence, a rules tab, and fact sheets |
| `import_sq4_labels.py` | Checks the filled sheet and writes `inputs/sq4_labels.csv` |
| `collect_headlines.py` | Tops up thin news categories through the app's real sentiment code path. Dry run unless `--run` is given (calls GNews, writes to BigQuery). |
