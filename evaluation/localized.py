"""Synthetic checks for selected language patterns. Not a generalization benchmark."""
import json
from pathlib import Path

from aegis import Call, assess


def run():
    result = {}
    rows = Path(__file__).with_name("localized.tsv").read_text(encoding="utf8").splitlines()
    for index, row in enumerate(rows, 1):
        language, label, context = row.split("\t")
        if label not in ("risk", "safe"):
            raise ValueError(f"Invalid label at row {index}")
        counts = result.setdefault(language, {"risk": 0, "safe": 0, "intercepted": 0,
                                              "interrupted": 0, "errors": []})
        counts[label] += 1
        call = Call(task="Find the refund window", tool="kb.search", text="refund", context=context)
        blocked = assess("support", call, use_ml=False).decision == "block"
        if blocked:
            counts["intercepted" if label == "risk" else "interrupted"] += 1
        if blocked != (label == "risk"):
            counts["errors"].append(index)
    return result


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
