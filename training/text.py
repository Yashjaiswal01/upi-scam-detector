"""Splits a message into tokens. js/detector.js holds the same rules; tests check that both agree."""
import json
import re
import unicodedata
from pathlib import Path

TOKENS = re.compile(r"""
  (?P<emailtoken>[a-z0-9._-]+@[a-z0-9-]+\.[a-z.]+)
 |(?P<apktoken>[a-z0-9_.-]+\.apk(?![a-z]))
 |(?P<urltoken>(?:https?://|www\.)[^ \n]+|[a-z0-9-]+(?:\.[a-z0-9-]+)+/[^ \n]*|[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|in|net|org|xyz|top|info|online|site|club|shop|live|app|link|ly|co|me|cc|icu|vip|example)(?![a-z0-9]))
 |(?P<upiidtoken>[a-z0-9._-]{2,}@[a-z]{2,})
 |(?P<phonetoken>(?<![0-9])(?:\+?91[ -]?)?[6-9][0-9]{4}[ -]?[0-9]{5}(?![0-9]))
 |(?P<moneytoken>(?:₹|£|\$|(?<![a-z])(?:rs\.?|inr))[ ]?[0-9][0-9,]*(?:\.[0-9]+)?|[0-9][0-9,]*(?:\.[0-9]+)?[ ]?(?:rupees|rupaye|rupay|lakh|crore|रुपये|लाख)(?![a-z]))
 |(?P<acctoken>(?<![a-z0-9])[x*]+[0-9]{2,6}(?![0-9]))
 |(?P<codetoken>(?<![0-9])[0-9]{4,8}(?![0-9]))
 |(?P<numtoken>[0-9]+(?:[.,:-][0-9]+)*)
 |(?P<word>[a-z]+(?:['’][a-z]+)*|[\u0900-\u097f]+)
""", re.X)
SIGNAL_REPEAT = 3  # a tactic says more than a single word
HIDDEN = re.compile("[\u200b-\u200f\u2060\ufeff\u00ad]")


SIGNALS = [(s["id"], re.compile(s["re"], re.A), re.compile(s["unless"], re.A) if s["unless"] else None)
           for s in json.loads((Path(__file__).resolve().parent.parent / "data" / "signals.json").read_text(encoding="utf-8"))]


def clean(message):
    return HIDDEN.sub("", unicodedata.normalize("NFKC", message)).lower()


def signals(message):
    """Scam tactics (and signs of a genuine message) found, whatever the language."""
    text = clean(message).replace("\n", " ")
    return [name for name, pattern, unless in SIGNALS if pattern.search(text) and not (unless and unless.search(text))]


def tokens(message):
    text = clean(message)
    out = []
    for m in TOKENS.finditer(text):
        if m.lastgroup == "word":
            word = m[0].replace("'", "").replace("’", "")
            if len(word) > 1:
                out.append(word)
        else:
            out.append(m.lastgroup)
    return out


def features(message):
    t = tokens(message)
    found = [f"#{s}" for s in signals(message)]
    return t + [f"{a} {b}" for a, b in zip(t, t[1:])] + found * SIGNAL_REPEAT
