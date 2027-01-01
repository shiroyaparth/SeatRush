"""Median of three Locust runs: python summarize.py <folder>"""
import csv
import sys
from pathlib import Path
from statistics import median

def read_run(path: Path) -> dict:
    with open(path, newline="") as file:
        rows = {row["Name"]: row for row in csv.DictReader(file)}
    total = rows["Aggregated"]
    return {
        "Successful req/s": float(total["Requests/s"]) - float(total["Failures/s"]),
        "Failed %": 100 * int(total["Failure Count"]) / int(total["Request Count"]),
        "List p95 ms": float(rows["list sections"]["95%"]),
        "Hold p95 ms": float(rows["hold"]["95%"]),
        "Pay p95 ms": float(rows["pay"]["95%"]),
    }

def summarize(folder: Path, label: str) -> dict:
    runs = [read_run(p) for p in sorted(Path(folder).glob(f"{label}-run*_stats.csv"))]
    if len(runs) != 3:
        raise SystemExit(f"Expected 3 '{label}' runs, found {len(runs)}")
    return {name: round(median(run[name] for run in runs), 2) for name in runs[0]}

def main() -> None:
    folder = Path(sys.argv[1])
    for label in ("before", "after"):
        print(label, summarize(folder, label))

if __name__ == "__main__":
    main()