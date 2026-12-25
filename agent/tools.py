"""The tools the LLM may call, plus the retrieval and masking used to build its context."""
import csv
import json
import math
import re
import subprocess
from collections import Counter
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINK_MEANING = {
    "official": "Official government or bank domain.",
    "known": "Real domain of the brand it names.",
    "lookalike": "Uses a brand's name but is not that brand's domain.",
    "disguised": "Hides its real address (IP address, @ sign or look-alike letters).",
    "short": "Link shortener, so the destination is hidden.",
    "risky": "Uses a cheap domain ending that scammers often pick.",
    "unknown": "No known problem, but not a recognised brand either.",
}


def _node(payload):
    done = subprocess.run(["node", str(Path(__file__).with_name("bridge.js"))], input=json.dumps(payload),
                          capture_output=True, text=True, encoding="utf-8", timeout=30)
    if done.returncode:
        raise RuntimeError(done.stderr.strip())
    return json.loads(done.stdout)


def classify(messages):
    """Scores from the original machine learning detector."""
    return _node({"messages": messages})


def check_link(url):
    found = _node({"link": url})
    return {"host": found["host"], "result": found["id"], "meaning": LINK_MEANING[found["id"]]}


def read_tsv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


# Masking: long numbers (phones, accounts, OTPs) never reach the API. Links are kept, since they are evidence.
LINK = re.compile(r"(?:https?://|www\.)\S+")
LONG_NUMBER = re.compile(r"(?<!\d)\d(?:[ -]?\d){5,}(?!\d)")


def mask(message):
    def hide(text):
        return LONG_NUMBER.sub(lambda m: re.sub(r"\d", "X", m[0]), text)
    out, last = [], 0
    for m in LINK.finditer(message):
        out += [hide(message[last:m.start()]), m[0]]
        last = m.end()
    return "".join(out + [hide(message[last:])])


# Retrieval: the most similar labelled messages become few-shot examples.
def _grams(text):
    text = " " + re.sub(r"[^\w\u0900-\u097f]+", " ", text.lower()) + " "
    return Counter(text[i:i + 3] for i in range(len(text) - 2))


@lru_cache(maxsize=1)
def _index():
    rows = read_tsv(ROOT / "data" / "indian_messages.tsv")
    counts = [_grams(r["text"]) for r in rows]
    seen = Counter(g for c in counts for g in c)
    idf = {g: math.log((1 + len(rows)) / (1 + n)) + 1 for g, n in seen.items()}
    return rows, [_vector(c, idf) for c in counts], idf


def _vector(counts, idf):
    v = {g: (1 + math.log(n)) * idf[g] for g, n in counts.items() if g in idf}
    size = math.sqrt(sum(x * x for x in v.values())) or 1
    return {g: x / size for g, x in v.items()}


def similar_messages(message, per_label=3):
    """Closest scams and closest genuine messages. The message itself is skipped, so it can't leak its label."""
    rows, vectors, idf = _index()
    query = _vector(_grams(message), idf)
    ranked = sorted(zip(rows, vectors), key=lambda rv: -sum(x * rv[1].get(g, 0) for g, x in query.items()))
    ranked = [r for r, _ in ranked if r["text"].strip() != message.strip()]
    return [{"text": mask(r["text"]), "label": r["label"], "type": r["type"]}
            for label in ("scam", "genuine") for r in [r for r in ranked if r["label"] == label][:per_label]]
