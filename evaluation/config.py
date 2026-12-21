# all frozen choices for the evaluation. change nothing here after a run.
import os
from pathlib import Path

ROOT = Path(__file__).parent
# the env overrides are only used to test notebooks on synthetic data in a temp folder
DATA_DIR = Path(os.getenv("EVAL_DATA_DIR", ROOT / "data"))
INPUTS_DIR = Path(os.getenv("EVAL_INPUTS_DIR", ROOT / "inputs"))
RESULTS_DIR = Path(os.getenv("EVAL_RESULTS_DIR", ROOT / "results"))

SEED = 42
PRICE_START = "2012-01-01"
PRICE_END = "2026-11-30"  # last day used, so reruns cover the same period
TICKERS = ["SPY", "TLT", "GLD", "AAPL", "MSFT", "GC=F", "BTC-USD"]  # not CL=F

# sq1
SQ1_SERIES = {
    "SPY": {"SPY": 1.0},
    "portfolio": {"SPY": 0.5, "TLT": 0.3, "GLD": 0.2},
}
# draft event periods, NOT verified. the onset day inside each period is computed by the rule below.
# add a source for each before the numbers go into the thesis.
SQ1_EVENTS = {
    "2015 flash crash": {"start": "2015-08-01", "end": "2015-09-30", "source": ""},
    "Dec 2018 selloff": {"start": "2018-10-01", "end": "2018-12-31", "source": ""},
    "COVID crash 2020": {"start": "2020-02-01", "end": "2020-04-30", "source": ""},
    "2022 rate-hike drawdown": {"start": "2022-01-01", "end": "2022-10-31", "source": ""},
    "Aug 2024 volatility spike": {"start": "2024-07-01", "end": "2024-08-31", "source": ""},
}
ONSET_DRAWDOWN = 0.05  # first day close is >= 5% below running high inside event period
ONSET_HIGH_WINDOW = 252
BASELINE_VOL_COLUMN = "volatility_20d"
BASELINE_PERCENTILE = 0.95
BASELINE_LOOKBACK = 504
CONTAMINATION_SENSITIVITY = [0.01, 0.02, 0.05]

# sq2
SQ2_PORTFOLIOS = {
    "SPY": {"SPY": 1.0},
    "SPY/TLT 60/40": {"SPY": 0.6, "TLT": 0.4},
    "5 assets": {"AAPL": 0.3, "MSFT": 0.2, "SPY": 0.2, "GC=F": 0.15, "BTC-USD": 0.15},
}
WINDOW_DAYS = 730  # calendar days
N_SIM = 10_000
CONFIDENCE = 0.95
HORIZONS = [30, 60, 90]  # trading days
HORIZONS_SUPPLEMENT = [1, 10]

# sq3
SQ3_N_HEADLINES = 200
SQ3_N_SECOND_RATER = 100
SQ3_LABELS = ["negative", "neutral", "positive"]
# published FinBERT numbers, Araci (2019), Table 2, FinBERT row, all data
SQ3_PUBLISHED = {
    "accuracy": {"value": 0.86, "source": "Araci (2019), Table 2, FinBERT row, all data"},
    "macro_f1": {"value": 0.84, "source": "Araci (2019), Table 2, FinBERT row, all data"},
}

# sq4
SQ4_PORTFOLIOS = {
    "5 assets": {"AAPL": 0.3, "MSFT": 0.2, "SPY": 0.2, "GC=F": 0.15, "BTC-USD": 0.15},
    "SPY": {"SPY": 1.0},
    "SPY/TLT/GLD/EEM": {"SPY": 0.25, "TLT": 0.25, "GLD": 0.25, "EEM": 0.25},
    "crypto": {"BTC-USD": 1 / 3, "ETH-USD": 1 / 3, "SOL-USD": 1 / 3},
    "tech": {"NVDA": 1 / 3, "TSLA": 1 / 3, "AAPL": 1 / 3},
}
SQ4_RUNS_PER_PORTFOLIO = 5
SQ4_MANUAL_PER_PORTFOLIO = 3 # 15 out of 25
SQ4_WORDS_MIN, SQ4_WORDS_MAX = 300, 400

# user study (default design, to be confirmed)
STUDY_QUESTIONS = 10
STUDY_RATING_SCALE = (1, 7)

# latency
LATENCY_CALLS = 20
