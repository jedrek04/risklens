# writes the sq4 reports. only the maintainer runs it (needs a gcloud login and the deployed api).
# default is a dry run that prints the plan and makes NO network call. --run calls the deployed api.
#
# for each portfolio in SQ4_PORTFOLIOS:
#   1. runs /risk/portfolio, /risk/anomalies and /risk/sentiment once, with the same default settings as
#      scripts/run_report.py, and saves the exact request body as inputs/sq4_reports/<slug>_request.json.
#      nothing is saved if one of the three fails, and the portfolio is skipped.
#   2. posts that same body to /risk/report until there are SQ4_RUNS_PER_PORTFOLIO successful reports, saved as
#      <slug>_run<k>.json (k in the order the reports succeeded). a failed call is replaced by another call, up to
#      MAX_CALLS calls per portfolio.
#   3. adds one row per call to inputs/sq4_reports/run_log.csv. a failed analysis step is one row with call 0.
# a portfolio whose request file already exists is skipped, so a frozen input is never replaced by accident.
# --overwrite deletes the old files of the portfolios it runs. the old log rows of a portfolio are always removed
# before it runs, so deleting a portfolio's files by hand and running again redoes only that portfolio.
# the files hold no personal data
# and are committed, so the notebook can read them.
import argparse
import csv
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from evaluation.config import INPUTS_DIR, SQ4_PORTFOLIOS, SQ4_RUNS_PER_PORTFOLIO

OUT_DIR = INPUTS_DIR / "sq4_reports"
LOG = OUT_DIR / "run_log.csv"
LOG_FIELDS = ["portfolio", "call", "http_status", "run", "attempts", "rejected_draft_issues", "note"]
MAX_CALLS = 10  # report calls per portfolio, failed ones included
ANALYSES = ("portfolio", "anomalies", "sentiment")  # /risk/<name>
# same as scripts/run_report.py without options: the api defaults (risk: horizon 10, n_sim 10000, days 730;
# anomalies: days 365). nothing is sent besides the portfolio.
SETTINGS = {"risk": "API defaults (horizon 10, n_sim 10000, days 730)", "anomalies": "API default (days 365)"}


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def check_portfolios() -> dict[str, list[dict]]:
    out, seen = {}, {}
    for name, weights in SQ4_PORTFOLIOS.items():
        s = slug(name)
        if s in seen:
            raise SystemExit(f"slug '{s}' is used by '{seen[s]}' and '{name}'")
        seen[s] = name
        if abs(sum(weights.values()) - 1.0) > 1e-4:
            raise SystemExit(f"{name}: weights sum to {sum(weights.values())}, not 1")
        out[name] = [{"ticker": t, "weight": w} for t, w in weights.items()]
    return out


def files_for(name: str) -> list[str]:
    s = slug(name)
    return [f"{s}_request.json"] + [f"{s}_run{k}.json" for k in range(1, SQ4_RUNS_PER_PORTFOLIO + 1)]


def existing(name: str) -> list[Path]:
    s = slug(name)
    return sorted(p for p in OUT_DIR.glob(f"{s}_*.json") if re.fullmatch(rf"{s}_(request|run\d+)\.json", p.name))


def print_plan(portfolios: dict[str, list[dict]]) -> None:
    n = len(portfolios)
    print(f"{n} portfolios, {SQ4_RUNS_PER_PORTFOLIO} reports each, output folder {OUT_DIR}\n")
    for name, assets in portfolios.items():
        print(f"{name}  (slug {slug(name)})")
        print("  " + ", ".join(f"{a['ticker']} {a['weight']:.4g}" for a in assets))
        for f in files_for(name):
            print(f"  -> {f}")
        old = existing(name)
        if old:
            print(f"  already on disk ({len(old)} files): skipped unless --overwrite")
    print()
    print("Settings:")
    print(f"  risk       {SETTINGS['risk']}")
    print(f"  anomalies  {SETTINGS['anomalies']}")
    print("  sentiment  no settings (the app's own window)")
    print(f"  report     POST /risk/report with the same saved body each time")
    print(f"  per portfolio: stop after {MAX_CALLS} report calls, failed ones included")
    print(f"\nCalls to the deployed api:")
    print(f"  analyses: {len(ANALYSES) * n} ({len(ANALYSES)} per portfolio, once each)")
    print(f"  reports:  at least {SQ4_RUNS_PER_PORTFOLIO * n} (every call succeeds), at most {MAX_CALLS * n}")
    print(f"  total:    {len(ANALYSES) * n + SQ4_RUNS_PER_PORTFOLIO * n} to {len(ANALYSES) * n + MAX_CALLS * n}")
    print(f"\nAlso written: {LOG.name} (one row per report call, {', '.join(LOG_FIELDS)})")


def append_log(row: dict) -> None:
    new = not LOG.exists()
    with open(LOG, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS)
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in LOG_FIELDS})


def drop_log_rows(name: str) -> None:
    if not LOG.exists():
        return
    with open(LOG, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["portfolio"] != name]
    with open(LOG, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS)
        w.writeheader()
        w.writerows(rows)


def analyse(client, name: str, portfolio: list[dict]) -> dict:
    r = client.post(f"/risk/{name}", json={"portfolio": portfolio})
    print(f"    {name:10s} HTTP {r.status_code}")
    r.raise_for_status()
    return r.json()


def run_portfolio(client, httpx, name: str, assets: list[dict]) -> None:
    s = slug(name)
    print(f"\n{name}: {', '.join(a['ticker'] for a in assets)}")

    # step 1: the three analyses. nothing is written unless all three work.
    try:
        with ThreadPoolExecutor(max_workers=len(ANALYSES)) as pool:
            futures = {n: pool.submit(analyse, client, n, assets) for n in ANALYSES}
            results = {n: f.result() for n, f in futures.items()}
    except Exception as e:
        note = f"analysis failed, portfolio skipped: {type(e).__name__}: {str(e)[:200]}"
        print("  " + note)
        append_log({"portfolio": name, "call": 0, "http_status": getattr(getattr(e, "response", None), "status_code", "error"),
                    "note": note})
        return

    body = {"portfolio": assets, "risk": results["portfolio"], "anomalies": results["anomalies"],
            "sentiment": results["sentiment"]}
    (OUT_DIR / f"{s}_request.json").write_text(json.dumps(body), encoding="utf-8")
    print(f"  saved {s}_request.json")

    # step 2: reports from the same body
    k, call = 0, 0
    while k < SQ4_RUNS_PER_PORTFOLIO and call < MAX_CALLS:
        call += 1
        start = time.time()
        row = {"portfolio": name, "call": call}
        try:
            r = client.post("/risk/report", json=body)
        except httpx.HTTPError as e:
            row.update({"http_status": "error", "note": f"{type(e).__name__}: {str(e)[:200]}"})
            append_log(row)
            print(f"  call {call}: no answer ({type(e).__name__}), {time.time() - start:.1f}s")
            continue

        row["http_status"] = r.status_code
        if r.status_code != 200:
            row["note"] = r.text[:200].replace("\n", " ")
            append_log(row)
            print(f"  call {call}: HTTP {r.status_code}, {time.time() - start:.1f}s, will replace it")
            continue

        data = r.json()
        k += 1
        saved = {key: data[key] for key in ("report", "markdown", "facts", "meta")}
        (OUT_DIR / f"{s}_run{k}.json").write_text(json.dumps(saved, indent=1), encoding="utf-8")
        meta = data["meta"]
        row.update({"run": k, "attempts": meta["attempts"],
                    "rejected_draft_issues": json.dumps(meta["rejected_draft_issues"])})
        append_log(row)
        print(f"  call {call}: HTTP 200, {time.time() - start:.1f}s, run {k}, attempts {meta['attempts']}")

    if k < SQ4_RUNS_PER_PORTFOLIO:
        print(f"  GAVE UP after {call} calls: {k} of {SQ4_RUNS_PER_PORTFOLIO} reports")
    else:
        print(f"  done: {k} reports in {call} calls")


def main():
    parser = argparse.ArgumentParser(description="Write the SQ4 reports. Dry run unless --run is given.")
    parser.add_argument("--run", action="store_true", help="call the deployed api (default is a dry run, no network)")
    parser.add_argument("--overwrite", action="store_true",
                        help="with --run: replace the files and log rows of portfolios that already have files")
    args = parser.parse_args()

    portfolios = check_portfolios()
    print_plan(portfolios)

    if not args.run:
        print("\ndry run, nothing called, nothing written. use --run to execute")
        return

    # imported here so the dry run never touches the network code
    import httpx
    from run_report import URL, get_token

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    client = httpx.Client(base_url=URL, headers={"Authorization": f"Bearer {get_token()}"}, timeout=300)

    for name, assets in portfolios.items():
        old = existing(name)
        if old and not args.overwrite:
            print(f"\n{name}: files already on disk, skipped (use --overwrite to replace them)")
            continue
        for p in old:
            p.unlink()
        drop_log_rows(name)  # also when the files were deleted by hand, so the log never holds two runs of one portfolio
        run_portfolio(client, httpx, name, assets)

    print(f"\nlog: {LOG}")


if __name__ == "__main__":
    main()
