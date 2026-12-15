# checks the two hand-filled sq3 sheets and writes the labels (no headline text) to inputs/sq3_labels.csv.
# reads only the sheets. labels are only stripped and lowercased, nothing else is corrected.
import csv
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from evaluation.config import SQ3_LABELS, SQ3_N_HEADLINES, SQ3_N_SECOND_RATER, INPUTS_DIR

HERE = Path(__file__).resolve().parent
AUTHOR_SHEET = HERE / "sq3_labeling_sheet.csv"
SECOND_SHEET = HERE / "sq3_second_rater_sheet.csv"
OUT = INPUTS_DIR / "sq3_labels.csv"
COLS = ["id", "ticker", "category", "source", "title", "label"]
SAME = ["ticker", "category", "source", "title"]


def read_sheet(path: Path, n: int, name: str) -> dict[int, dict]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != COLS:
            raise SystemExit(f"{name}: columns are {reader.fieldnames}, expected {COLS}")
        rows = list(reader)

    problems = []
    ids, bad_id = [], []
    for r in rows:
        try:
            ids.append(int(r["id"].strip()))
        except ValueError:
            bad_id.append(r["id"])
    if bad_id:
        problems.append(f"non-numeric ids: {bad_id}")
    counts = Counter(ids)
    dup = sorted(i for i, c in counts.items() if c > 1)
    out_of_range = sorted(i for i in counts if not 1 <= i <= n)
    missing = sorted(set(range(1, n + 1)) - set(counts))
    if dup:
        problems.append(f"duplicated ids: {dup}")
    if out_of_range:
        problems.append(f"ids outside 1..{n}: {out_of_range}")
    if missing:
        problems.append(f"missing ids: {missing}")
    if problems:
        raise SystemExit(f"{name}: " + "; ".join(problems))

    by_id = {}
    blank, invalid = [], []
    for r in rows:
        i = int(r["id"].strip())
        label = r["label"].strip().lower()
        if not label:
            blank.append(i)
        elif label not in SQ3_LABELS:
            invalid.append(i)
        r["label"] = label
        by_id[i] = r
    if blank or invalid:
        msg = []
        if blank:
            msg.append(f"blank labels at ids: {sorted(blank)}")
        if invalid:
            msg.append(f"invalid labels (allowed {SQ3_LABELS}) at ids: {sorted(invalid)}")
        raise SystemExit(f"{name}: " + "; ".join(msg))
    return by_id


def main():
    author = read_sheet(AUTHOR_SHEET, SQ3_N_HEADLINES, "author sheet")
    second = read_sheet(SECOND_SHEET, SQ3_N_SECOND_RATER, "second rater sheet")

    differ = sorted(i for i in second if any(author[i][c] != second[i][c] for c in SAME))
    if differ:
        raise SystemExit(f"ticker/category/source/title differ between the sheets at ids: {differ}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "label_author", "label_second"])
        for i in range(1, SQ3_N_HEADLINES + 1):
            w.writerow([i, author[i]["label"], second[i]["label"] if i in second else ""])
    print(f"wrote {OUT} ({SQ3_N_HEADLINES} rows)\n")

    def show(title, counter):
        print(title)
        for k in SQ3_LABELS:
            print(f"  {k:10s}{counter[k]}")

    show(f"author, all {SQ3_N_HEADLINES}", Counter(r["label"] for r in author.values()))
    show(f"author, ids 1..{SQ3_N_SECOND_RATER}", Counter(author[i]["label"] for i in second))
    show(f"second rater, ids 1..{SQ3_N_SECOND_RATER}", Counter(r["label"] for r in second.values()))

    same = sum(author[i]["label"] == second[i]["label"] for i in second)
    print(f"\nagreement: {same} of {len(second)} ids, {100 * same / len(second):.1f}%")

    table = Counter((author[i]["label"], second[i]["label"]) for i in second)
    print("\nrows = author, columns = second rater")
    print(f"  {'':10s}" + "".join(f"{k:>10s}" for k in SQ3_LABELS))
    for a in SQ3_LABELS:
        print(f"  {a:10s}" + "".join(f"{table[(a, b)]:>10d}" for b in SQ3_LABELS))


if __name__ == "__main__":
    main()
