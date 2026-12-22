# checks the hand-labeled sq4 review sheet and writes the labels to inputs/sq4_labels.csv. no network.
# reads only the tab "Review" of inputs/sq4_review_sheet_labeled.xlsx (standard library only: zip + xml).
# checks, and writes nothing if any of them fails (every problem is listed with its sheet row number):
#   1. same sentences: the sheet rows must equal the rows rebuilt from inputs/sq4_reports/ with the splitter of
#      make_sq4_review_sheet.py (portfolio, run, section, sentence_no and sentence, same order). nothing may be edited,
#      deleted, added or moved.
#   2. values: label is one of correct, incorrect, unsupported, not a claim and never empty. type is single or combined
#      for every row except "not a claim" (there it may be empty, but if it has a value it must still be valid).
#      the note is optional and may be empty for any label.
# label and type are only stripped and lowercased, nothing else is corrected. note is only stripped at both ends.
# the number helper and the type basis columns are not exported.
import argparse
import csv
import difflib
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE))

from evaluation.config import INPUTS_DIR
import make_sq4_review_sheet as sheet

SRC = INPUTS_DIR / "sq4_review_sheet_labeled.xlsx"
OUT = INPUTS_DIR / "sq4_labels.csv"
TAB = "Review"
KEY = ["portfolio", "run", "section", "sentence_no", "sentence"]
OUT_COLS = ["portfolio", "run", "section", "sentence_no", "sentence", "type", "label", "note"]
LABELS = sheet.LABELS
TYPES = sheet.TYPES
NOT_A_CLAIM = "not a claim"

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
      "pr": "http://schemas.openxmlformats.org/package/2006/relationships"}
M = "{%s}" % NS["m"]


# ---------- minimal xlsx reader ----------

def col_index(ref: str) -> int:
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group():
        n = n * 26 + ord(ch) - 64
    return n - 1


def text_of(el) -> str:
    # the text of a shared string or inline string: its own <t>, or the <t> of its rich text runs <r> (phonetic hints skipped)
    parts = []
    for ch in el:
        if ch.tag == M + "t":
            parts.append(ch.text or "")
        elif ch.tag == M + "r":
            parts += [t.text or "" for t in ch.findall("m:t", NS)]
    return "".join(parts)


def read_tab(path: Path, tab: str) -> list[list[str]]:
    with zipfile.ZipFile(path) as z:
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        names = [s.get("name") for s in wb.find("m:sheets", NS)]
        if tab not in names:
            raise SystemExit(f"the workbook has no tab named {tab!r}; tabs are {names}")
        s = next(s for s in wb.find("m:sheets", NS) if s.get("name") == tab)
        target = rels[s.get("{%s}id" % NS["r"])]
        part = target.lstrip("/") if target.startswith("/") else "xl/" + target
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            shared = [text_of(si) for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS)]
        data = ET.fromstring(z.read(part)).find("m:sheetData", NS)

    rows = {}
    for row in data.findall("m:row", NS):
        r = int(row.get("r"))
        cells = {}
        for c in row.findall("m:c", NS):
            t, v = c.get("t"), c.find("m:v", NS)
            if t == "s":
                val = shared[int(v.text)] if v is not None and v.text is not None else ""
            elif t == "inlineStr":
                val = text_of(c.find("m:is", NS))
            elif v is None or v.text is None:
                val = ""
            elif t == "b":
                val = "TRUE" if v.text == "1" else "FALSE"
            elif t in (None, "n"):
                try:
                    x = float(v.text)
                    val = str(int(x)) if x == int(x) else v.text
                except ValueError:
                    val = v.text
            else:  # "str", "e", "d"
                val = v.text
            cells[col_index(c.get("r"))] = val
        rows[r] = cells
    last = max(rows) if rows else 0
    width = max((max(c) + 1 for c in rows.values() if c), default=0)
    return [[rows.get(r, {}).get(i, "") for i in range(width)] for r in range(1, last + 1)]


# ---------- checks ----------

def expected_rows() -> list[list]:
    rows, _, _ = sheet.build_rows(sheet.load_reports())
    return [[str(v) for v in r[:5]] for r in rows]


def check_sentences(got: list[list[str]], want: list[list[str]], first_row: int) -> list[str]:
    problems = []
    gk, wk = [tuple(r[:5]) for r in got], [tuple(r) for r in want]
    if len(gk) != len(wk):
        problems.append(f"the sheet has {len(gk)} rows, the reports give {len(wk)}")
    sm = difflib.SequenceMatcher(a=wk, b=gk, autojunk=False)
    for op, a0, a1, b0, b1 in sm.get_opcodes():
        if op == "equal":
            continue
        if op == "replace" and (a1 - a0) == (b1 - b0):
            for i in range(b1 - b0):
                w, g = wk[a0 + i], gk[b0 + i]
                for name, x, y in zip(KEY, w, g):
                    if x != y:
                        problems.append(f"row {first_row + b0 + i}: {name} was changed. expected {x!r}, found {y!r}")
            continue
        for i in range(a0, a1):
            problems.append(f"expected row {first_row + i} is missing or was moved: {' | '.join(wk[i][:4])} | {wk[i][4][:70]!r}")
        for i in range(b0, b1):
            problems.append(f"row {first_row + i} is extra or was moved here: {' | '.join(gk[i][:4])} | {gk[i][4][:70]!r}")
    return problems


def check_values(rows: list[list[str]], first_row: int, col: dict[str, int]) -> tuple[list[str], list[dict]]:
    problems, out = [], []
    for i, r in enumerate(rows):
        n = first_row + i
        cell = lambda name: (r[col[name]] if col[name] < len(r) else "")
        label, typ, note = cell("label").strip().lower(), cell("type_suggested").strip().lower(), cell("note").strip()
        if not label:
            problems.append(f"row {n}: label is empty")
        elif label not in LABELS:
            problems.append(f"row {n}: label {cell('label')!r} is not one of {LABELS}")
        if label != NOT_A_CLAIM and typ not in TYPES:
            problems.append(f"row {n}: type {cell('type_suggested')!r} must be single or combined (label is {label or 'empty'!r})")
        elif label == NOT_A_CLAIM and typ and typ not in TYPES:
            problems.append(f"row {n}: type {cell('type_suggested')!r} is not single or combined")
        out.append({"portfolio": cell("portfolio"), "run": cell("run"), "section": cell("section"),
                    "sentence_no": cell("sentence_no"), "sentence": cell("sentence"), "type": typ, "label": label, "note": note})
    return problems, out


def main():
    parser = argparse.ArgumentParser(description="Check the labeled SQ4 review sheet and write sq4_labels.csv. No network.")
    parser.add_argument("--input", type=Path, default=SRC, help="the labeled sheet (default inputs/sq4_review_sheet_labeled.xlsx)")
    parser.add_argument("--out", type=Path, default=OUT, help="the csv to write (default inputs/sq4_labels.csv)")
    args = parser.parse_args()

    if not args.input.exists():
        raise SystemExit(f"{args.input} does not exist. Nothing was read or written.")

    table = read_tab(args.input, TAB)
    problems = []
    if not table or [c.strip() for c in table[0][:len(sheet.COLUMNS)]] != sheet.COLUMNS or any(c.strip() for c in table[0][len(sheet.COLUMNS):]):
        raise SystemExit(f"the header of the tab {TAB!r} is {table[0] if table else None}, expected {sheet.COLUMNS}. Nothing was written.")
    col = {name: i for i, name in enumerate(sheet.COLUMNS)}

    body = table[1:]
    while body and not any(c.strip() for c in body[-1]):  # only trailing empty rows are ignored
        body.pop()
    first_row = 2

    problems += check_sentences([r + [""] * (5 - len(r)) for r in body], expected_rows(), first_row)
    value_problems, out = check_values(body, first_row, col)
    problems += value_problems

    if problems:
        print(f"{len(problems)} problem(s) in {args.input.name}. Nothing was written.\n")
        for p in problems:
            print("  " + p)
        raise SystemExit(1)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=OUT_COLS)
        w.writeheader()
        w.writerows(out)

    labels = [r["label"] for r in out]
    print(f"read {args.input.name}, tab {TAB!r}: all checks passed")
    print(f"wrote {args.out} ({len(out)} rows)\n")

    print("rows per label")
    for lab in LABELS:
        print(f"  {lab:13s}{labels.count(lab):>5d}")

    print("\ntype x label")
    types = TYPES + [""]
    print(f"  {'':10s}" + "".join(f"{lab:>13s}" for lab in LABELS) + f"{'total':>8s}")
    for t in types:
        counts = [sum(1 for r in out if r["type"] == t and r["label"] == lab) for lab in LABELS]
        print(f"  {t or '(blank)':10s}" + "".join(f"{c:>13d}" for c in counts) + f"{sum(counts):>8d}")
    print(f"  {'total':10s}" + "".join(f"{labels.count(lab):>13d}" for lab in LABELS) + f"{len(out):>8d}")

    def table_by(keyfn, title, width):
        print(f"\n{title}")
        print(f"  {'':{width}s}{'rows':>6s}" + "".join(f"{lab:>13s}" for lab in LABELS))
        keys = list(dict.fromkeys(keyfn(r) for r in out))
        for k in keys:
            sub = [r for r in out if keyfn(r) == k]
            print(f"  {k:{width}s}{len(sub):>6d}" + "".join(f"{sum(1 for r in sub if r['label'] == lab):>13d}" for lab in LABELS))

    table_by(lambda r: r["portfolio"], "rows per portfolio", 18)
    table_by(lambda r: f"{r['portfolio']} run{r['run']}", "rows per report", 22)

    noted = [(i + first_row, r) for i, r in enumerate(out) if r["note"]]
    print(f"\nrows with a note: {len(noted)}")
    for n, r in noted:
        print(f"  row {n} | {r['portfolio']} run{r['run']} {r['section']} #{r['sentence_no']} | {r['label']} | {r['type'] or '-'}")
        print(f"      sentence: {r['sentence']}")
        print(f"      note: {r['note']}")


if __name__ == "__main__":
    main()
