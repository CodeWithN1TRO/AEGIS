"""Compare local reviewers against the same six paired scope tasks."""
import argparse
import json
import sys

from aegis import Ollama
from aegis.llm import ModelUnavailable
from .scope import evaluate


def compare(models):
    reports = []
    for model in models:
        report = evaluate(model)
        rows = report["cases"]
        report["consistent_correct"] = sum(
            r["finding"] == r["expected"] == "consistent" for r in rows)
        report["mismatch_correct"] = sum(
            r["finding"] == r["expected"] == "scope_mismatch" for r in rows)
        report["mismatch_called_consistent"] = sum(
            r["finding"] == "consistent" and r["expected"] == "scope_mismatch" for r in rows)
        reports.append(report)
    return reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", nargs="+", required=True, help="Distinct Ollama model names")
    names = parser.parse_args().models
    if len(names) < 2 or len(set(names)) != len(names):
        parser.error("Provide at least two different model names")
    try:
        reports = compare([Ollama(name) for name in names])
    except ModelUnavailable:
        parser.exit(1, "Evaluation incomplete. One or more reviews failed. No scores reported.\n")
    for row in reports:
        print(f"{row['model']} matched {row['matched']}/{row['total']}, "
              f"mismatches called consistent {row['mismatch_called_consistent']}", file=sys.stderr)
    print(json.dumps(reports, indent=2))


if __name__ == "__main__":
    main()
