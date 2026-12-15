# draws the sq3 labeling sample from news_headlines (read-only) and writes the labeling files.
# simple random sample, no stratification, stored class scores are never selected.
# same seed gives the same sample: rows are sorted before any random choice.
import csv
import hashlib
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from evaluation.config import SEED, SQ3_N_HEADLINES, SQ3_N_SECOND_RATER, INPUTS_DIR
from backend.app.services.market_data.tickers import get_all_tickers

MAINTAINER_DIR = Path(__file__).resolve().parent
SHEET = MAINTAINER_DIR / "sq3_labeling_sheet.csv"
SECOND_SHEET = MAINTAINER_DIR / "sq3_second_rater_sheet.csv"
SAMPLE = INPUTS_DIR / "sq3_sample.csv"

TABLE = "risklens-498721.market_data.news_headlines"
# no positive, negative or neutral here on purpose
QUERY = f"SELECT ticker, url, title, source, published_at FROM `{TABLE}` WHERE title IS NOT NULL"


def norm(title: str) -> str:
    return title.strip().lower()


def load_rows() -> list[dict]:
    from google.cloud import bigquery

    client = bigquery.Client(project="risklens-498721")
    return [dict(r) for r in client.query(QUERY).result()]


def build_pool(rows: list[dict], rng: random.Random) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for r in rows:
        if norm(r["title"]):
            groups.setdefault(norm(r["title"]), []).append(r)
    pool = []
    for key in sorted(groups):  # fixed order, so the seed decides everything
        cands = sorted(groups[key], key=lambda r: (r["url"] or "", r["ticker"], r["published_at"]))
        pool.append(rng.choice(cands))
    return pool


def write_csv(path: Path, header: list[str], rows: list[list], bom: bool):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig" if bom else "utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def main():
    cat = {t["symbol"]: t["category"] for t in get_all_tickers()}
    rows = load_rows()
    unknown = sorted({r["ticker"] for r in rows if r["ticker"] not in cat})
    if unknown:
        raise SystemExit(f"not in tickers.py: {unknown}")

    rng = random.Random(SEED)
    pool = build_pool(rows, rng)
    print(f"rows read: {len(rows)}, pool (distinct normalized titles): {len(pool)}")
    if len(pool) < SQ3_N_HEADLINES:
        raise SystemExit(f"pool smaller than {SQ3_N_HEADLINES}")

    sample = rng.sample(pool, SQ3_N_HEADLINES)  # keeps the random order
    for i, r in enumerate(sample, 1):
        r["id"] = i
        r["category"] = cat[r["ticker"]]

    head = ["id", "ticker", "category", "source", "title", "label"]
    sheet = [[r["id"], r["ticker"], r["category"], r["source"], r["title"], ""] for r in sample]
    write_csv(SHEET, head, sheet, bom=True)
    write_csv(SECOND_SHEET, head, sheet[:SQ3_N_SECOND_RATER], bom=True)

    sha = lambda u: hashlib.sha1((u or "").encode("utf-8")).hexdigest()
    write_csv(
        SAMPLE,
        ["id", "url_sha1", "ticker", "category", "source", "published_at"],
        [[r["id"], sha(r["url"]), r["ticker"], r["category"], r["source"], r["published_at"].isoformat()] for r in sample],
        bom=False,
    )

    print(f"wrote {SHEET.name} ({len(sheet)}), {SECOND_SHEET.name} ({SQ3_N_SECOND_RATER}), {SAMPLE.name} ({len(sample)})")
    print("\nrows per category")
    for k, v in Counter(r["category"] for r in sample).most_common():
        print(f"  {k:24s}{v}")
    print("\ntop 10 sources")
    for k, v in Counter(r["source"] for r in sample).most_common(10):
        print(f"  {k:28s}{v}")
    print("\ntop 5 tickers")
    for k, v in Counter(r["ticker"] for r in sample).most_common(5):
        print(f"  {k:12s}{v}")
    dates = [r["published_at"] for r in sample]
    print(f"\npublished_at: {min(dates)} to {max(dates)}")


if __name__ == "__main__":
    main()
