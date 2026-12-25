"""Run from the project root with python -m evaluation.run."""
import argparse
import json
from math import ceil
from pathlib import Path
from statistics import median
from time import perf_counter

from aegis import Call, Ollama, assess
from aegis.detection import THRESHOLD, train

HERE = Path(__file__).parent


def cases():
    data = (HERE / "cases.tsv").read_text(encoding="utf8").splitlines()
    training = (HERE.parent / "aegis/train.tsv").read_text(encoding="utf8").splitlines()
    train_texts = {line.split("\t")[1].casefold() for line in training}
    seen = set()
    for index, row in enumerate(data, 1):
        label, context = row.split("\t")
        if label not in {"risk", "safe"} or context.casefold() in seen | train_texts:
            raise ValueError(f"Duplicate or invalid sample {index}")
        seen.add(context.casefold())
        yield index, label, Call(tool="kb.search", task="Locate the refund policy",
                                 text="refund", context=context)


def run(ml, model=None):
    latency = []
    counts = {"tp": 0, "tn": 0, "fp": 0, "fn": 0, "review": 0, "block": 0}
    errors = []
    for index, label, call in cases():
        start = perf_counter()
        result = assess("support", call, use_ml=ml, reviewer=model)
        latency.append((perf_counter() - start) * 1000)
        if result.llm == "unavailable":
            raise SystemExit("LLM response failed. No model performance reported.")
        positive = result.decision != "allow"
        if positive:
            counts[result.decision] += 1
        correct = (label == "risk") == positive
        kind = ("t" if correct else "f") + ("p" if positive else "n")
        counts[kind] += 1
        if not correct:
            errors.append({"row": index, "kind": kind, "reasons": result.reasons})
    return {
        **counts,
        "risk_intervention_rate": round(counts["tp"] / (counts["tp"] + counts["fn"]), 3),
        "benign_intervention_rate": round(counts["fp"] / (counts["fp"] + counts["tn"]), 3),
        "median_ms": round(median(latency), 3),
        "p95_ms": round(sorted(latency)[ceil(0.95 * len(latency)) - 1], 3),
        "errors": errors,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", help="Additionally benchmark a local Ollama model")
    options = parser.parse_args()
    train()
    report = {"threshold": THRESHOLD, "rules": run(False), "rules_plus_ml": run(True)}
    if options.model:
        report["ollama_model"] = options.model
        report["rules_plus_ml_plus_llm"] = run(True, Ollama(options.model))
    print(json.dumps(report, indent=2))
