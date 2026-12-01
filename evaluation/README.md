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
