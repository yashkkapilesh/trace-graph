"""Deterministic text matching: tokenizer, light stemmer, TF-IDF and cosine similarity.

Standard library only. Same input, same vectors, same scores.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Iterable

STOPWORDS = frozenset({
    "a", "able", "about", "above", "add", "added", "adding", "adds", "after", "again",
    "against", "all", "also", "am", "an", "and", "any", "are", "as", "at", "be", "because",
    "been", "before", "being", "below", "between", "both", "but", "by", "can", "chore",
    "closes", "could", "covers", "did", "do", "docs", "does", "doing", "down", "during", "each",
    "every", "feat", "few", "fix", "fixes", "for", "from", "further", "get", "got", "had",
    "has", "have", "having", "he", "her", "here", "hers", "him", "his", "honestly", "how", "i",
    "if", "implement", "implements", "in", "into", "is", "it", "its", "itself", "just", "let",
    "lets", "like", "make", "makes", "me", "more", "most", "must", "my", "need", "needs", "new",
    "no", "nor", "not", "now", "of", "off", "on", "once", "one", "only", "or", "other", "our",
    "ours", "out", "over", "own", "per", "perf", "really", "ref", "refs", "resolves", "right",
    "same", "see", "shall", "she", "should", "so", "some", "such", "test", "tests", "than",
    "that", "the", "their", "theirs", "them", "then", "there", "these", "they", "thing",
    "things", "this", "those", "through", "time", "to", "today", "too", "under", "until", "up",
    "use", "used", "using", "very", "via", "want", "wants", "was", "we", "were", "what", "when",
    "where", "which", "while", "who", "whom", "why", "will", "with", "would", "you", "your",
    "yours", "yourself", "yourselves"
})

# Number words used in test names ("under_two_seconds") folded to digits.
NUMBER_WORDS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6",
                "seven": "7", "eight": "8", "nine": "9", "ten": "10", "thirty": "30",
                "ninety": "90"}

_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
_TOKEN = re.compile(r"[a-z0-9]+")


def stem(word: str) -> str:
    """A tiny suffix stripper: good enough to match 'exports'/'exporting'/'exported'."""
    w = word
    for suf, rep in (("ies", "y"), ("sses", "ss"), ("ing", ""), ("ed", ""), ("es", ""),
                     ("s", ""), ("ly", "")):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            w = w[: len(w) - len(suf)] + rep
            break
    if len(w) > 4 and w[-1] == w[-2] and w[-1] not in "aeiouls":
        w = w[:-1]  # "filterring" -> "filter", "shipp" -> "ship"
    return w


def tokens(text: str) -> list[str]:
    """Lowercase word tokens with snake_case and camelCase split, stopwords removed, stemmed."""
    text = _CAMEL.sub(" ", str(text)).replace("_", " ")
    out = []
    for raw in _TOKEN.findall(text.lower()):
        raw = NUMBER_WORDS.get(raw, raw)
        if raw in STOPWORDS or (len(raw) < 2 and not raw.isdigit()):
            continue
        out.append(stem(raw))
    return out


class TfIdf:
    """TF-IDF vectors over a fixed corpus of documents keyed by id."""

    def __init__(self, docs: dict[str, str]):
        self.tf: dict[str, Counter[str]] = {k: Counter(tokens(v)) for k, v in sorted(docs.items())}
        df: Counter[str] = Counter()
        for tf in self.tf.values():
            df.update(tf.keys())
        n = max(1, len(self.tf))
        self.idf = {t: math.log((1 + n) / (1 + c)) + 1.0 for t, c in df.items()}
        self.vec: dict[str, dict[str, float]] = {}
        for k, tf in self.tf.items():
            v = {t: (1 + math.log(c)) * self.idf[t] for t, c in tf.items()}
            norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
            self.vec[k] = {t: x / norm for t, x in v.items()}

    def query_vector(self, text: str) -> dict[str, float]:
        tf = Counter(tokens(text))
        v = {t: (1 + math.log(c)) * self.idf.get(t, 1.0) for t, c in tf.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / norm for t, x in v.items()}

    def cosine(self, a: str, b: str) -> float:
        return cosine(self.vec.get(a, {}), self.vec.get(b, {}))

    def shared_terms(self, a: str, b: str, limit: int = 4) -> list[str]:
        va, vb = self.vec.get(a, {}), self.vec.get(b, {})
        common = sorted(set(va) & set(vb), key=lambda t: (-va[t] * vb[t], t))
        return common[:limit]

    def search(self, query: str, ids: Iterable[str]) -> list[tuple[str, float]]:
        q = self.query_vector(query)
        scored = [(k, cosine(q, self.vec.get(k, {}))) for k in ids]
        return sorted((s for s in scored if s[1] > 0), key=lambda s: (-s[1], s[0]))


def cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(t, 0.0) for t, x in a.items())
