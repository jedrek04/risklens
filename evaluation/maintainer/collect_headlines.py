# tops up news_headlines with the real app code path (SentimentService.analyze).
# default is a dry run that prints the plan. --run calls gnews and writes to bigquery.
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.app.services.market_data.tickers import get_all_tickers

# categories that are thin or empty in news_headlines. chosen by hand, first tickers in tickers.py order
TICKERS = [
    "BNB-USD", "XRP-USD",  # crypto
    "SCHD", "VIG",  # etf_dividend
    "XLK", "SMH",  # etf_tech
    "ICLN", "VDE",  # etf_energy_materials
    "XLF", "XLV", "XLP", "XLY", "XLU", "XLRE", "XLC",  # etf_other_sectors
    "XLI", "XLB",  # etf_energy_materials (sector spdrs)
    "UUP",  # market_indexes
    "ADYEN.AS", "PHIA.AS",  # stocks_europe
    "0700.HK", "0005.HK",  # stocks_asia
    "GOOGL",  # stocks_us_technology
    "JPM", "GS",  # stocks_us_finance
    "LLY", "UNH",  # stocks_us_healthcare
    "AMZN", "NFLX",  # stocks_us_consumer
    "BA", "CAT",  # stocks_us_industrials
    "CVX", "COP",  # stocks_us_energy
    "PLD", "AMT",  # stocks_us_realestate
    "DUK", "SO",  # stocks_us_utilities
    "KO", "PEP",  # stocks_us_staples
    "VZ", "T",  # stocks_us_telecom
    "NEM", "FCX",  # stocks_us_materials
]
# fixed search or filter bugs since the first collection (plurals, theme queries) plus new country etfs.
# run on a different day than TICKERS to stay under the daily limit
RETRY = ["EEM", "VWO", "GDX", "URA", "VTI", "EPOL", "INDA"]
DAILY_LIMIT = 100  # gnews free plan


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--set", choices=["main", "retry"], default="main")
    p.add_argument("--run", action="store_true", help="call gnews and write to bigquery")
    args = p.parse_args()

    tickers = TICKERS if args.set == "main" else RETRY
    cat = {t["symbol"]: t["category"] for t in get_all_tickers()}
    unknown = [t for t in tickers if t not in cat]
    if unknown:
        raise SystemExit(f"not in tickers.py: {unknown}")

    print(f"{len(tickers)} tickers, {len(set(cat[t] for t in tickers))} categories")
    print(f"expected gnews requests: {len(tickers)} to {2 * len(tickers)} (limit {DAILY_LIMIT}/day)")
    for t in tickers:
        print(f"  {t:10s} {cat[t]}")

    if not args.run:
        print("dry run, nothing called. use --run to execute")
        return

    from backend.app.services.sentiment.finbert import FinBERTScorer
    from backend.app.services.sentiment.gnews import GNewsClient
    from backend.app.services.sentiment import service as service_module
    from backend.app.services.sentiment.service import SentimentService
    from backend.app.services.sentiment.store import BigQueryStore

    # gnews free plan keeps 30 days, the app reads 7. a longer window gives more headlines per run
    service_module.WINDOW_DAYS = 30
    service = SentimentService(GNewsClient(), BigQueryStore(), FinBERTScorer())
    out = service.analyze(tickers)
    for a in out["assets"]:
        print(f"{a['ticker']:10s} {a['status']:15s} {a['headlines']} headlines")


if __name__ == "__main__":
    main()
