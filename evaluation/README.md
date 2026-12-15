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
- `01_sq1_anomaly` .. `05_sq4_user_study` notebooks (added step by step)
- `inputs/` small committed inputs for sq3, sq4 and the user study (no headline text)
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
