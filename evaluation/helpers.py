# helpers for the evaluation notebooks: tests, benchmarks, metrics and plot style
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import chi2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import config

# ---------- var backtest tests ----------


def _xlogy(x, y):
    # x * log(y) with 0 * log(0) = 0
    return 0.0 if x == 0 else x * np.log(y)


def kupiec_pof(x: int, n: int, p: float) -> dict:
    """proportion of failures test. x exceedances in n days, p expected exceedance rate."""
    phat = x / n
    ll0 = _xlogy(n - x, 1 - p) + _xlogy(x, p)
    ll1 = _xlogy(n - x, 1 - phat) + _xlogy(x, phat)
    lr = float(max(-2 * (ll0 - ll1), 0.0)) + 0.0
    return {"x": x, "n": n, "expected": n * p, "rate": phat, "lr": lr, "p_value": float(chi2.sf(lr, 1))}


def christoffersen_independence(hits) -> dict:
    """first order markov independence test. only valid on non-overlapping windows."""
    h = np.asarray(hits, dtype=int)
    a, b = h[:-1], h[1:]
    n00 = int(((a == 0) & (b == 0)).sum())
    n01 = int(((a == 0) & (b == 1)).sum())
    n10 = int(((a == 1) & (b == 0)).sum())
    n11 = int(((a == 1) & (b == 1)).sum())
    n0, n1 = n00 + n01, n10 + n11
    pi0 = n01 / n0 if n0 else 0.0
    pi1 = n11 / n1 if n1 else 0.0
    pi = (n01 + n11) / (n0 + n1)
    ll0 = _xlogy(n00 + n10, 1 - pi) + _xlogy(n01 + n11, pi)
    ll1 = _xlogy(n00, 1 - pi0) + _xlogy(n01, pi0) + _xlogy(n10, 1 - pi1) + _xlogy(n11, pi1)
    lr = float(max(-2 * (ll0 - ll1), 0.0)) + 0.0
    return {"n00": n00, "n01": n01, "n10": n10, "n11": n11, "lr": lr, "p_value": float(chi2.sf(lr, 1))}


def christoffersen_cc(hits, p: float) -> dict:
    """conditional coverage: kupiec plus independence, chi-square with 2 degrees of freedom."""
    h = np.asarray(hits, dtype=int)
    pof = kupiec_pof(int(h.sum()), len(h), p)
    ind = christoffersen_independence(h)
    lr = pof["lr"] + ind["lr"]
    return {"lr": lr, "p_value": float(chi2.sf(lr, 2)), "lr_pof": pof["lr"], "lr_ind": ind["lr"]}


# ---------- benchmarks ----------


def historical_simulation(prices: pd.DataFrame, weights: np.ndarray, horizon: int, confidence: float) -> dict:
    """var and cvar from the portfolio's own h-day buy-and-hold losses inside the window.
    prices is wide (date x ticker) for the window, weights in the same column order."""
    p = prices.to_numpy()
    if len(p) <= horizon:
        raise ValueError("window shorter than horizon")
    simple = p[horizon:] / p[:-horizon] - 1
    losses = -(simple @ np.asarray(weights))
    var = float(np.percentile(losses, confidence * 100))
    return {"var": var, "cvar": float(losses[losses >= var].mean()), "n_paths": len(losses)}


def constant_vols(returns: pd.DataFrame, horizon: int) -> np.ndarray:
    """(horizon, n_assets) daily volatility, each asset's sample std over the window."""
    return np.tile(returns.std().to_numpy(), (horizon, 1))


# ---------- anomaly baseline ----------


def volatility_baseline(vol: pd.Series, percentile: float = 0.95, lookback: int = 504) -> pd.Series:
    """flag a day when vol is above its own trailing percentile over the previous lookback days."""
    threshold = vol.rolling(lookback).quantile(percentile).shift(1)
    return (vol > threshold).fillna(False)


def match_flag_rate(vol: pd.Series, target_rate: float, lookback: int = 504) -> float:
    """percentile whose overall flag rate equals the target (bisection)."""
    valid = vol.rolling(lookback).quantile(0.5).shift(1).notna()
    lo, hi = 0.5, 0.9999
    for _ in range(40):
        mid = (lo + hi) / 2
        rate = volatility_baseline(vol, mid, lookback)[valid].mean()
        lo, hi = (mid, hi) if rate > target_rate else (lo, mid)
    return (lo + hi) / 2


# ---------- intervals ----------


def bootstrap_ci(stat, n: int, n_boot: int = 2000, alpha: float = 0.05, seed: int = config.SEED):
    """iid bootstrap. stat takes an index array and returns a number."""
    rng = np.random.default_rng(seed)
    vals = np.array([stat(rng.integers(0, n, n)) for _ in range(n_boot)])
    return float(np.percentile(vals, 100 * alpha / 2)), float(np.percentile(vals, 100 * (1 - alpha / 2)))


def block_bootstrap_ci(x, block: int, n_boot: int = 2000, alpha: float = 0.05, seed: int = config.SEED):
    """moving block bootstrap of the mean, for overlapping windows."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    rng = np.random.default_rng(seed)
    n_blocks = int(np.ceil(n / block))
    starts_max = n - block + 1
    means = np.empty(n_boot)
    for i in range(n_boot):
        starts = rng.integers(0, starts_max, n_blocks)
        means[i] = np.concatenate([x[s:s + block] for s in starts])[:n].mean()
    return float(np.percentile(means, 100 * alpha / 2)), float(np.percentile(means, 100 * (1 - alpha / 2)))


def wilson_interval(k: int, n: int, z: float = 1.96):
    if n == 0:
        return float("nan"), float("nan")
    phat = k / n
    denom = 1 + z**2 / n
    centre = (phat + z**2 / (2 * n)) / denom
    half = z * np.sqrt(phat * (1 - phat) / n + z**2 / (4 * n**2)) / denom
    return float(centre - half), float(centre + half)


# ---------- classification metrics ----------


def per_class_prf(y_true, y_pred, labels=config.SQ3_LABELS) -> pd.DataFrame:
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    rows = []
    for lab in labels:
        tp = int(((y_true == lab) & (y_pred == lab)).sum())
        fp = int(((y_true != lab) & (y_pred == lab)).sum())
        fn = int(((y_true == lab) & (y_pred != lab)).sum())
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        rows.append({"label": lab, "precision": prec, "recall": rec, "f1": f1, "support": int((y_true == lab).sum())})
    return pd.DataFrame(rows)


def macro_f1(y_true, y_pred, labels=config.SQ3_LABELS) -> float:
    return float(per_class_prf(y_true, y_pred, labels)["f1"].mean())


def accuracy(y_true, y_pred) -> float:
    return float((np.asarray(y_true) == np.asarray(y_pred)).mean())


def confusion(y_true, y_pred, labels=config.SQ3_LABELS) -> pd.DataFrame:
    m = pd.crosstab(pd.Categorical(y_true, labels), pd.Categorical(y_pred, labels), dropna=False)
    m.index.name, m.columns.name = "true", "predicted"
    return m


def majority_baseline(y_true) -> dict:
    vals, counts = np.unique(np.asarray(y_true), return_counts=True)
    return {"label": str(vals[counts.argmax()]), "accuracy": float(counts.max() / counts.sum())}


def cohen_kappa(a, b, labels=config.SQ3_LABELS) -> float:
    a, b = np.asarray(a), np.asarray(b)
    po = (a == b).mean()
    pe = sum((a == lab).mean() * (b == lab).mean() for lab in labels)
    return float((po - pe) / (1 - pe)) if pe < 1 else float("nan")


# ---------- output ----------


def fmt_int(n) -> str:
    return f"{int(round(n)):,}".replace(",", " ")


def fmt_df(df: pd.DataFrame, digits: int = 3) -> pd.DataFrame:
    # digit grouping with spaces for ints, fixed decimals for floats, for printing only
    def one(v):
        if isinstance(v, (int, np.integer)):
            return fmt_int(v)
        if isinstance(v, (float, np.floating)):
            return f"{v:,.{digits}f}".replace(",", " ")
        return v
    return df.map(one)


def plot_style():
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "figure.dpi": 100, "savefig.dpi": 300, "figure.figsize": (8, 4.5),
        "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
        "grid.alpha": 0.25, "axes.titlesize": 11, "axes.labelsize": 10, "legend.frameon": False,
        "font.size": 10, "savefig.bbox": "tight",
    })


def save_fig(fig, name: str) -> Path:
    config.RESULTS_DIR.mkdir(exist_ok=True)
    path = config.RESULTS_DIR / f"{name}.png"
    fig.savefig(path, dpi=300)
    return path


def save_table(df: pd.DataFrame, name: str, index: bool = False) -> Path:
    config.RESULTS_DIR.mkdir(exist_ok=True)
    path = config.RESULTS_DIR / f"{name}.csv"
    df.to_csv(path, index=index)
    return path


# ---------- data ----------


def load_close_prices(tickers, start: str = config.PRICE_START, refresh: bool = False,
                      end: str = config.PRICE_END) -> pd.DataFrame:
    """long frame (ticker, date, close, volume) like the app's load_prices.
    downloads with the app's own fetch_price_history (yahoo, auto_adjust=True) and caches in data/."""
    from backend.app.services.market_data.data_fetcher import fetch_price_history

    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    days = (pd.Timestamp.today().normalize() - pd.Timestamp(start)).days
    frames = []
    for t in tickers:
        path = config.DATA_DIR / f"{t.replace('=', '_')}_{start}.csv"
        if refresh or not path.exists():
            fetch_price_history(t, days)[["ticker", "date", "close", "volume"]].to_csv(path, index=False)
        # always read the file, a fresh download and a cached one differ in the last decimals otherwise
        df = pd.read_csv(path, parse_dates=["date"])
        frames.append(df[df["date"] <= end])
    return pd.concat(frames, ignore_index=True)
