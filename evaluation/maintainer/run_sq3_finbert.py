# needs the app's environment (the main venv, not venv_eval): it uses the app's FinBERT code and the headline
# titles. only the maintainer runs it.
# scores the 200 sq3 titles with the app's own FinBERTScorer (same model, same text, same batching and max length)
# and writes id + class probabilities only. needs torch and transformers, no cloud login for the scoring.
# the stored-score comparison at the end reads bigquery (read-only) and needs a login. it is skipped if that fails.
import csv
import hashlib
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from evaluation.config import SQ3_N_HEADLINES, INPUTS_DIR
from backend.app.services.sentiment import finbert
from backend.app.services.sentiment.finbert import FinBERTScorer

HERE = Path(__file__).resolve().parent
SHEET = HERE / "sq3_labeling_sheet.csv"
SAMPLE = INPUTS_DIR / "sq3_sample.csv"
OUT = INPUTS_DIR / "sq3_finbert.csv"
TABLE = "risklens-498721.market_data.news_headlines"


def read_titles() -> list[tuple[int, str]]:
    with open(SHEET, newline="", encoding="utf-8-sig") as f:
        rows = sorted(((int(r["id"]), r["title"]) for r in csv.DictReader(f)), key=lambda x: x[0])
    if [i for i, _ in rows] != list(range(1, SQ3_N_HEADLINES + 1)):
        raise SystemExit(f"sheet ids are not 1..{SQ3_N_HEADLINES}")
    return rows


def stored_argmax(sample_rows: list[dict]) -> dict[int, str] | None:
    # read-only. returns id -> argmax class of the stored scores, held in memory only
    try:
        from google.cloud import bigquery

        client = bigquery.Client(project="risklens-498721")
        stored = {}
        for r in client.query(f"SELECT ticker, url, positive, negative, neutral FROM `{TABLE}`").result():
            sha = hashlib.sha1((r["url"] or "").encode("utf-8")).hexdigest()
            scores = {"positive": r["positive"], "negative": r["negative"], "neutral": r["neutral"]}
            stored[(sha, r["ticker"])] = max(scores, key=scores.get)
    except Exception as e:  # no credentials or no network
        print(f"\nstored-score check skipped: {type(e).__name__}: {e}")
        return None
    return {int(s["id"]): stored.get((s["url_sha1"], s["ticker"])) for s in sample_rows}


def main():
    rows = read_titles()
    scorer = FinBERTScorer()
    scores = scorer.score([t for _, t in rows])  # dicts keyed by the model's own id2label names
    model = scorer._model
    classes = [model.config.id2label[i].lower() for i in sorted(model.config.id2label)]
    revision = getattr(model.config, "_commit_hash", None)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id"] + [f"p_{c}" for c in sorted(classes)])
        for (i, _), s in zip(rows, scores):
            w.writerow([i] + [f"{s[c]:.8f}" for c in sorted(classes)])

    sums = [sum(s.values()) for s in scores]
    pred = {i: max(s, key=s.get) for (i, _), s in zip(rows, scores)}

    print(f"model: {finbert.MODEL}  revision: {revision}  id2label order: {classes}")
    print(f"batch size {finbert.BATCH_SIZE}, max length {finbert.MAX_LENGTH}")
    print(f"rows written: {len(rows)} to {OUT}")
    print(f"probabilities sum to 1 (abs diff < 1e-5) in all rows: {all(abs(x - 1) < 1e-5 for x in sums)}"
          f"  (min {min(sums):.7f}, max {max(sums):.7f})")
    print("predicted classes (argmax):")
    c = Counter(pred.values())
    for k in sorted(classes):
        print(f"  {k:10s}{c[k]}")

    with open(SAMPLE, newline="", encoding="utf-8") as f:
        sample_rows = list(csv.DictReader(f))
    old = stored_argmax(sample_rows)
    if old is not None:
        missing = [i for i, v in old.items() if v is None]
        same = sum(old[i] == pred[i] for i in pred if old[i] is not None)
        print(f"\nsame argmax as the stored scores: {same} of {len(pred) - len(missing)} matched rows"
              f" ({len(missing)} without a stored match)")


if __name__ == "__main__":
    main()
