# writes the sq3 rows where finbert's class differs from the author's label, with the headline text, for reading by hand.
# the output has headline text, so it is git-ignored and never committed. prints counts only, no titles.
# only the maintainer runs it (needs the labeling sheet, which is not committed).
import csv
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from evaluation.config import SQ3_LABELS, SQ3_N_HEADLINES, INPUTS_DIR

HERE = Path(__file__).resolve().parent
SHEET = HERE / "sq3_labeling_sheet.csv"
LABELS = INPUTS_DIR / "sq3_labels.csv"
FINBERT = INPUTS_DIR / "sq3_finbert.csv"
OUT = HERE / "sq3_errors_private.csv"


def read(path: Path, encoding: str) -> dict[int, dict]:
    with open(path, newline="", encoding=encoding) as f:
        rows = {int(r["id"]): r for r in csv.DictReader(f)}
    if sorted(rows) != list(range(1, SQ3_N_HEADLINES + 1)):
        raise SystemExit(f"{path.name}: ids are not 1..{SQ3_N_HEADLINES}")
    return rows


def main():
    sheet = read(SHEET, "utf-8-sig")
    labels = read(LABELS, "utf-8")
    probs = read(FINBERT, "utf-8")

    out = []
    for i in range(1, SQ3_N_HEADLINES + 1):
        p = {c: float(probs[i][f"p_{c}"]) for c in SQ3_LABELS}
        pred = max(p, key=p.get)  # class with the highest probability, as in the notebook
        author = labels[i]["label_author"]
        if pred != author:
            out.append({
                "id": i, "ticker": sheet[i]["ticker"], "category": sheet[i]["category"],
                "label_author": author, "finbert_class": pred,
                **{f"p_{c}": probs[i][f"p_{c}"] for c in sorted(SQ3_LABELS)},
                "title": sheet[i]["title"],
            })
    out.sort(key=lambda r: (r["label_author"], r["finbert_class"], r["id"]))

    cols = ["id", "ticker", "category", "label_author", "finbert_class", "p_negative", "p_neutral", "p_positive", "title"]
    with open(OUT, "w", newline="", encoding="utf-8-sig") as f:  # BOM so Excel opens it correctly
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(out)

    print(f"wrote {OUT.name}: {len(out)} rows where FinBERT differs from the author's label")
    for (a, b), n in sorted(Counter((r["label_author"], r["finbert_class"]) for r in out).items()):
        print(f"  human {a:9s} finbert {b:9s} {n}")


if __name__ == "__main__":
    main()
