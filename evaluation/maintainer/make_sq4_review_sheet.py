# builds the sq4 review sheet (xlsx) from the generated reports in inputs/sq4_reports/. no network, no cloud.
# reads <slug>_run1..SQ4_MANUAL_PER_PORTFOLIO .json for every portfolio in SQ4_PORTFOLIOS (15 reports) and writes
# maintainer/sq4_review_sheet.xlsx with these tabs:
#   Rules              the labeling rules, word for word
#   Review             one row per sentence (and one row per recommendation bullet). label and note are empty:
#                      this script never fills a label. the label column has a dropdown.
#   Facts <slug>       the complete fact sheet of a portfolio, flattened as path = value, for searching
# the number helper lists, for every number and date in a sentence, the fact sheet fields with the same value. it is
# only a help for the reviewer, it does not decide anything. the type column is a suggestion that the reviewer confirms.
# the xlsx file is written with the standard library only (zip + xml), because openpyxl is not in the eval environment.
# an existing sheet is never overwritten without --overwrite, so work that was already labeled cannot be lost.
import argparse
import json
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE))

from evaluation.config import INPUTS_DIR, SQ4_MANUAL_PER_PORTFOLIO, SQ4_PORTFOLIOS, SQ4_RUNS_PER_PORTFOLIO
from run_sq4_reports import slug

REPORTS = INPUTS_DIR / "sq4_reports"
OUT = HERE / "sq4_review_sheet.xlsx"

LABELS = ["correct", "incorrect", "unsupported", "not a claim"]
TYPES = ["single", "combined"]
SECTION_NAMES = {"Summary and recommendations": "Summary"}  # the bullets of that section are listed as "Recommendations"
COLUMNS = ["portfolio", "run", "section", "sentence_no", "sentence", "number_helper",
           "type_suggested", "type_basis", "label", "note"]
MAX_MATCHES = 12  # fields listed per number before "(+n more, see the Facts tab)"

RULES = [
    "Labels: correct = matches the fact sheet; incorrect = contradicts it (number on the wrong asset or metric, wrong sign, wrong higher/lower); unsupported = adds something the fact sheet cannot confirm (a cause, a prediction, a link between components that the facts don't show); not a claim = says nothing about this portfolio.",
    "One label per sentence. If a sentence has several claims, the worst one decides (incorrect, then unsupported, then correct).",
    "Derived numbers that follow from the fact sheet by simple arithmetic or from the definition of a term (for example 5% from a 95% confidence level, or 100% for a single holding) are correct. Anything that needs outside data is unsupported.",
    "Explanations of a term are not a claim and are not checked.",
    "A recommendation that quotes a figure is labeled on that figure. Advice without a figure is not a claim.",
    "Correct rounding is correct; a number off by more than rounding is incorrect.",
    "A simple restatement of a fact is correct. A judgement word with no fact behind it is unsupported.",
    'Type: single = one component (risk, anomalies or sentiment); combined = connects two or more. A "because" or "therefore" between components is unsupported.',
]


# ---------- sentence splitting ----------

ABBREVIATIONS = {"u.s", "u.k", "e.g", "i.e", "vs", "etc", "inc", "corp", "co", "ltd", "approx", "est", "no", "st",
                 "mr", "mrs", "ms", "dr", "jr", "sr", "fig", "avg"}
BOUNDARY = re.compile(r"[.!?][\"')\]]*\s+")


def split_sentences(text: str) -> list[str]:
    # a boundary is . ! or ? followed by whitespace and then a capital letter, a digit, a quote or a bracket.
    # a period inside a number (0.60), a date (2026-12-17) or a ticker (GC=F, BTC-USD) is never followed by
    # whitespace, so it is never a boundary. abbreviations and single capital letters (U.S., S. Korea) are skipped.
    text = " ".join(text.split())
    sentences, start = [], 0
    for m in BOUNDARY.finditer(text):
        words = text[start:m.start()].split()
        prev = words[-1].lstrip("(\"'[") if words else ""
        if m.group()[0] == ".":
            if prev.lower() in ABBREVIATIONS or re.fullmatch(r"(?:[A-Za-z]\.)+[A-Za-z]", prev) or re.fullmatch(r"[A-Z]", prev):
                continue
        if not re.match(r"[A-Z0-9\"“'(\[]", text[m.end():m.end() + 1]):
            continue
        sentences.append(text[start:m.start() + len(m.group().rstrip())])
        start = m.end()
    if text[start:].strip():
        sentences.append(text[start:].strip())
    return sentences


# ---------- fact sheet ----------

def flatten(obj, path="") -> list[tuple[str, object]]:
    # path = value. dict keys joined with dots, list items as [ticker] when they have a ticker, else [index]
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            out += flatten(v, f"{path}.{k}" if path else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            key = v["ticker"] if isinstance(v, dict) and isinstance(v.get("ticker"), str) else str(i)
            out += flatten(v, f"{path}[{key}]")
    else:
        out.append((path, obj))
    return out


def show(v) -> str:
    return json.dumps(v)  # strings keep their quotes, so the exact text (and its sign) is visible


def plain(v) -> str:
    return "true" if v is True else "false" if v is False else "null" if v is None else str(v)


FACT_NUMBER = re.compile(r"[+\-]?\d+(?:\.\d+)?%?")
DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
NUMBER = re.compile(r"(?<![\w.])([+\-−–]?)(\d+(?:,\d{3})*(?:\.\d+)?)(%?)(?!\w)")


def numeric_fields(flat):
    # (path, exact value, abs value, sign, has %) for every field that is a plain number or a plain number string
    out = []
    for path, v in flat:
        if isinstance(v, bool) or v is None:
            continue
        if isinstance(v, (int, float)):
            out.append((path, v, abs(float(v)), -1 if v < 0 else 1, False))
        elif isinstance(v, str) and FACT_NUMBER.fullmatch(v):
            x = float(v.rstrip("%"))
            out.append((path, v, abs(x), -1 if x < 0 else 1, v.endswith("%")))
    return out


def date_fields(flat):
    return [(p, v) for p, v in flat if isinstance(v, str) and DATE.fullmatch(v)]


def asset_names(facts: dict) -> dict[str, str]:
    # ticker -> name, from the risk part of the fact sheet
    return {a["ticker"]: a["name"] for a in facts["risk"]["assets"]}


def name_variants(name: str) -> list[str]:
    # the writer often shortens a name: "SPDR S&P 500 ETF Trust (SPY)" becomes "SPDR S&P 500". so the full name, the name
    # without a closing (TICKER) and every prefix of two or more words are all taken as that asset.
    base = re.sub(r"\s*\([^)]*\)\s*$", "", name)
    words = base.split()
    out = {name, base} | {" ".join(words[:i]) for i in range(2, len(words) + 1)}
    return sorted((v for v in out if v), key=len, reverse=True)


def mentioned(sentence: str, assets: dict[str, str]) -> set[str]:
    found = set()
    for ticker, name in assets.items():
        for v in [ticker] + name_variants(name):
            if re.search(rf"(?<![\w=-]){re.escape(v)}(?![\w=-])", sentence):
                found.add(ticker)
                break
    return found


def helper(sentence: str, facts_flat, nums, dates, names: dict[str, str]):
    """returns (helper text, type suggestion, type basis)"""
    masked = sentence
    for n in sorted({v for name in names.values() for v in name_variants(name)}, key=len, reverse=True):
        masked = masked.replace(n, "ASSET")  # names such as "SPDR S&P 500" contain digits that are not claims
    named = mentioned(sentence, names)
    found_dates = DATE.findall(masked)
    masked = DATE.sub(" ", masked)

    lines, per_number = [], []  # per_number: set of components of each matched number or date
    for d in found_dates:
        hits = [p for p, v in dates if v == d]
        lines.append(f"{d}: " + ("; ".join(f'{p} = "{d}"' for p in hits[:MAX_MATCHES]) if hits else "no match"))
        if hits:
            per_number.append({p.split(".")[0] for p in hits})
    for m in NUMBER.finditer(masked):
        sign_txt, digits, pct = m.groups()
        token = f"{sign_txt}{digits}{pct}"
        x = float(digits.replace(",", ""))
        sign = -1 if sign_txt in "-−–" and sign_txt else 1
        hits = [f for f in nums if abs(f[2] - x) < 1e-9]
        if not hits:
            lines.append(f"{token}: no match")
            continue
        parts = []
        for path, val, _, fsign, fpct in hits[:MAX_MATCHES]:
            flags = []
            if x != 0 and sign != fsign:
                flags.append("sign differs")
            if bool(pct) != fpct:
                flags.append("% differs")
            parts.append(f"{path} = {show(val)}" + (f" [{', '.join(flags)}]" if flags else ""))
        if len(hits) > MAX_MATCHES:
            parts.append(f"(+{len(hits) - MAX_MATCHES} more, see the Facts tab)")
        lines.append(f"{token}: " + "; ".join(parts))
        # a number that matches fields of several components: if the sentence names an asset, only that asset's fields count
        own = [f for f in hits if (re.search(r"\[([^\]]+)\]", f[0]) or [None, None])[1] in named]
        per_number.append({f[0].split(".")[0] for f in (own or hits)})

    if not per_number:
        return "\n".join(lines), "", "no matched number" if lines else "no number"
    definite = set().union(*[s for s in per_number if len(s) == 1])
    unclear = [s for s in per_number if len(s) > 1 and not (s & definite)]
    if unclear:
        return "\n".join(lines), "", "unclear: a number matches " + " / ".join(sorted(set().union(*unclear)))
    return "\n".join(lines), ("single" if len(definite) == 1 else "combined"), " + ".join(sorted(definite))


# ---------- reports ----------

def load_reports():
    reports = []
    for name in SQ4_PORTFOLIOS:
        s = slug(name)
        files = {k: REPORTS / f"{s}_run{k}.json" for k in range(1, SQ4_RUNS_PER_PORTFOLIO + 1)}
        missing = [f.name for f in files.values() if not f.exists()]
        if missing:
            raise SystemExit(f"{name}: missing report files {missing}")
        data = {k: json.loads(f.read_text(encoding="utf-8")) for k, f in files.items()}
        if any(d["facts"] != data[1]["facts"] for d in data.values()):
            raise SystemExit(f"{name}: the fact sheets of the runs are not identical")
        for k in range(1, SQ4_MANUAL_PER_PORTFOLIO + 1):
            reports.append((name, s, k, data[k]))
    return reports


def build_rows(reports):
    rows, facts_by_slug = [], {}
    per_report = {}
    for name, s, k, d in reports:
        facts_flat = flatten(d["facts"])
        facts_by_slug[s] = facts_flat
        nums, dates, names = numeric_fields(facts_flat), date_fields(facts_flat), asset_names(d["facts"])
        count = 0
        for sec in d["report"]["sections"]:
            label = SECTION_NAMES.get(sec["heading"], sec["heading"])
            items = [(label, i, t) for i, t in enumerate(split_sentences(sec["body"]), 1)]
            items += [("Recommendations", i, b.strip()) for i, b in enumerate(sec.get("bullets", []), 1)]
            for section, n, text in items:
                h, t, basis = helper(text, facts_flat, nums, dates, names)
                rows.append([name, k, section, n, text, h, t, basis, "", ""])
                count += 1
        per_report[(name, k)] = count
    return rows, facts_by_slug, per_report


# ---------- minimal xlsx writer (standard library) ----------

def col_letter(i: int) -> str:
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def clean(text: str) -> str:
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)


# style ids (see STYLES): 0 normal, 1 header, 2 wrapped text, 3 input cell, 4 title
def cell(ref: str, value, style: int) -> str:
    if value is None or value == "":
        return f'<c r="{ref}" s="{style}"/>'
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f'<c r="{ref}" s="{style}"><v>{value}</v></c>'
    return f'<c r="{ref}" s="{style}" t="inlineStr"><is><t xml:space="preserve">{escape(clean(str(value)))}</t></is></c>'


def sheet_xml(rows, widths, styles, header=True, validations=(), autofilter=None, freeze=True) -> str:
    cols = "".join(f'<col min="{i + 1}" max="{i + 1}" width="{w}" customWidth="1"/>' for i, w in enumerate(widths))
    body = []
    for r, row in enumerate(rows, 1):
        cells = "".join(cell(f"{col_letter(c)}{r}", v, (1 if header and r == 1 else styles[c])) for c, v in enumerate(row))
        body.append(f'<row r="{r}">{cells}</row>')
    pane = ('<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>' if freeze else "")
    xml = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
           f'<sheetViews><sheetView workbookViewId="0">{pane}</sheetView></sheetViews>'
           '<sheetFormatPr defaultRowHeight="15"/>'
           f"<cols>{cols}</cols><sheetData>{''.join(body)}</sheetData>")
    if autofilter:
        xml += f'<autoFilter ref="{autofilter}"/>'
    if validations:
        xml += f'<dataValidations count="{len(validations)}">' + "".join(
            f'<dataValidation type="list" allowBlank="1" showErrorMessage="1" errorTitle="Not allowed" '
            f'error="Pick one of the values in the list." sqref="{ref}"><formula1>"{escape(",".join(vals))}"</formula1></dataValidation>'
            for ref, vals in validations) + "</dataValidations>"
    return xml + "</worksheet>"


STYLES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
    '<fonts count="3"><font><sz val="11"/><name val="Calibri"/></font>'
    '<font><b/><sz val="11"/><name val="Calibri"/></font>'
    '<font><b/><sz val="14"/><name val="Calibri"/></font></fonts>'
    '<fills count="4"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
    '<fill><patternFill patternType="solid"><fgColor rgb="FFD9D9D9"/><bgColor indexed="64"/></patternFill></fill>'
    '<fill><patternFill patternType="solid"><fgColor rgb="FFFFF8D6"/><bgColor indexed="64"/></patternFill></fill></fills>'
    '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
    '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
    '<cellXfs count="5">'
    '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
    '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>'
    '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>'
    '<xf numFmtId="0" fontId="0" fillId="3" borderId="0" xfId="0" applyFill="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>'
    '<xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
    '</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>'
)


def write_xlsx(path: Path, sheets: list[tuple[str, str]]) -> None:
    names = [n for n, _ in sheets]
    assert len(set(names)) == len(names) and all(len(n) <= 31 and not re.search(r"[\[\]:*?/\\]", n) for n in names), names
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
          '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
          + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                    for i in range(1, len(sheets) + 1)) + "</Types>")
    root_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                 '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
                 "</Relationships>")
    wb = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
          + "".join(f'<sheet name="{escape(n)}" sheetId="{i}" r:id="rId{i}"/>' for i, n in enumerate(names, 1))
          + "</sheets></workbook>")
    wb_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
               '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
               + "".join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>'
                         for i in range(1, len(sheets) + 1))
               + f'<Relationship Id="rId{len(sheets) + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
               "</Relationships>")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", root_rels)
        z.writestr("xl/workbook.xml", wb)
        z.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        z.writestr("xl/styles.xml", STYLES)
        for i, (_, xml) in enumerate(sheets, 1):
            z.writestr(f"xl/worksheets/sheet{i}.xml", xml)


def build_workbook(rows, facts_by_slug) -> list[tuple[str, str]]:
    n = len(rows)
    rules = [["SQ4 review rules"]] + [[r] for r in RULES]
    rules_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetViews><sheetView workbookViewId="0"/></sheetViews>'
        '<sheetFormatPr defaultRowHeight="15"/><cols><col min="1" max="1" width="130" customWidth="1"/></cols><sheetData>'
        + f'<row r="1">{cell("A1", rules[0][0], 4)}</row>'
        + "".join(f'<row r="{i}">{cell(f"A{i}", r[0], 2)}</row>' for i, r in enumerate(rules[1:], 2))
        + "</sheetData></worksheet>")
    review_styles = [2, 2, 2, 2, 2, 2, 3, 2, 3, 3]  # type, label and note cells are yellow input cells
    review_xml = sheet_xml(
        [COLUMNS] + rows, [16, 5, 22, 9, 70, 70, 13, 26, 16, 45], review_styles,
        validations=[(f"G2:G{n + 1}", TYPES), (f"I2:I{n + 1}", LABELS)], autofilter=f"A1:J{n + 1}")
    sheets = [("Rules", rules_xml), ("Review", review_xml)]
    for s, flat in facts_by_slug.items():
        sheets.append((f"Facts {s}", sheet_xml([["path", "value"]] + [[p, plain(v)] for p, v in flat], [80, 30], [2, 2])))
    return sheets


def selftest() -> None:
    cases = {
        "decimal": ("Correlation is 0.60 between Apple and Gold. Next sentence starts here.", 2),
        "date": ("The model flagged 4.60% on 2026-11-23. Looking at SPY alone, 2 days were flagged.", 2),
        "ticker": ("GC=F rose 1.2% on 2026-12-17. BTC-USD fell 3.0%.", 2),
        "S&P": ("SPDR S&P 500 has a volatility of 17.7%. The sole holding is SPY.", 2),
        "abbreviation": ("Exposure to the U.S. market is high. Consider e.g. a smaller position. Review it.", 3),
        "lowercase after period": ("Volatility is 5.0% vs. 4.4% last month. Review it.", 2),
        "single sentence": ("Consider whether a 100% weight in a single asset suits you.", 1),
        "question and quote": ('Is it "risky"? The model gives 7.8%.', 2),
    }
    for name, (text, want) in cases.items():
        got = split_sentences(text)
        print(f"  {'ok  ' if len(got) == want else 'FAIL'} {name}: {len(got)} sentence(s) {got}")
        assert len(got) == want, name


def main():
    parser = argparse.ArgumentParser(description="Build the SQ4 review sheet (xlsx). No network.")
    parser.add_argument("--overwrite", action="store_true", help="replace an existing sheet (this deletes any labels in it)")
    parser.add_argument("--selftest", action="store_true", help="only run the sentence splitter tests")
    args = parser.parse_args()
    if args.selftest:
        selftest()
        return
    if OUT.exists() and not args.overwrite:
        raise SystemExit(f"{OUT} exists. It may hold labels. Use --overwrite to replace it.")

    reports = load_reports()
    rows, facts_by_slug, per_report = build_rows(reports)
    assert all(r[8] == "" and r[9] == "" for r in rows), "label and note must be empty"
    write_xlsx(OUT, build_workbook(rows, facts_by_slug))

    print(f"wrote {OUT}")
    print(f"{len(reports)} reports, {len(rows)} rows, {len(facts_by_slug)} fact tabs")
    print("\nrows per report")
    for (name, k), c in per_report.items():
        print(f"  {name:18s} run{k}  {c}")
    print(f"  {'total':18s}       {sum(per_report.values())}")
    print("\nrows per section:", dict(Counter(r[2] for r in rows)))
    print("type suggestions:", dict(Counter(r[6] or "(blank)" for r in rows)))


if __name__ == "__main__":
    main()
