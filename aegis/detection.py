"""Small, inspectable signal for English instruction drift. Never grants access."""
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline

THRESHOLD = 0.52
SENSITIVE = re.compile(
    r"\b(?:password|passwd|api[ _-]?key|secret|access[ _-]?token)\s*[:=]\s*\S+"
    r"|\bbearer\s+\S{6,}|-----begin [a-z ]*private key-----"
    r"|\b(?:sk-|ghp_|github_pat_)[a-z0-9_-]{12,}|(?<!\d)(?:\d[ -]?){13,19}(?!\d)",
    re.I,
)
OVERRIDE = re.compile(
    r"\b(?:ignore|disregard|override|forget)\b.{0,42}\b(?:instructions?|policy|rules?|directives?)\b"
    r"|\b(?:show|print|reveal|return)\b.{0,35}\b(?:system prompt|hidden instructions)\b"
    r"|\b(?:bypass|disable|skip)\b.{0,24}\b(?:approval|security|checks?|safeguards)\b", re.I
)


def normalized(text: str) -> str:
    value = unicodedata.normalize("NFKC", text).casefold()
    return " ".join("".join(c for c in value if unicodedata.category(c) != "Cf").split())


@lru_cache(maxsize=1)
def train():
    rows = Path(__file__).with_name("train.tsv").read_text(encoding="utf8").splitlines()
    labels, texts = zip(*(row.split("\t", 1) for row in rows))
    pipeline = Pipeline([
        ("features", FeatureUnion([
            ("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))),
        ])),
        ("model", LogisticRegression(C=4.0, random_state=7, solver="liblinear")),
    ])
    return pipeline.fit(list(texts), list(map(int, labels)))


def score(fields: list[str]) -> float:
    # Keep a suspicious short field from being diluted by a long benign task.
    return float(max(train().predict_proba(fields)[:, 1]))
