"""Trains the scam model, tests it, and writes js/model.js and reports/predictions.json.

Run:  pip install -r training/requirements.txt, then python training/train.py, then node training/report.js
"""
import csv
import json
import urllib.request
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.pipeline import make_pipeline

from text import features

ROOT = Path(__file__).resolve().parent.parent
UCI_FILE = ROOT / "data" / "uci_sms.tsv"
UCI_URL = "https://raw.githubusercontent.com/justmarkham/pycon-2016-tutorial/master/data/sms.tsv"
PUBLIC_SHARE = 0.2  # how much the old UK and Singapore messages count next to the Indian ones
C = 5
WEIGHT_TOTAL = 1000


def load_uci():
    if not UCI_FILE.exists():
        urllib.request.urlretrieve(UCI_URL, UCI_FILE)
    seen, X, y = set(), [], []
    for line in UCI_FILE.read_text(encoding="utf-8").splitlines():
        label, text = line.split("\t", 1)
        if text not in seen:  # repeated messages would leak from training into testing
            seen.add(text)
            X.append(text)
            y.append(int(label == "spam"))
    return X, y


def load(name):
    with open(ROOT / "data" / name, encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    return [r["text"] for r in rows], [int(r["label"] == "scam") for r in rows], [r["type"] for r in rows]


def fit(uci, indian):
    X = uci[0] + indian[0]
    y = np.array(uci[1] + indian[1])
    public = np.arange(len(y)) < len(uci[0])
    w = np.ones(len(y))
    for group, share in ((public, PUBLIC_SHARE), (~public, 1 - PUBLIC_SHARE)):
        for c in (0, 1):  # scams and genuine messages count equally
            w[group & (y == c)] = share / 2 / max((group & (y == c)).sum(), 1)
    w *= WEIGHT_TOTAL / w.sum()
    model = make_pipeline(TfidfVectorizer(analyzer=features, sublinear_tf=True, min_df=2),
                          LogisticRegression(C=C, max_iter=2000))
    return model.fit(X, y, logisticregression__sample_weight=w)


def main():
    uX, uy = load_uci()
    iX, iy, itype = load("indian_messages.tsv")
    hX, hy, htype = load("holdout_messages.tsv")
    pick = lambda items, idx: [items[i] for i in idx]
    prob = lambda m, X: m.predict_proba(X)[:, 1].tolist()
    out = []
    add = lambda test, X, y, t, p: out.extend(
        dict(test=test, text=a, label=b, type=c, p=round(d, 4)) for a, b, c, d in zip(X, y, t, p))

    # 1. Public SMS data: 80% to learn, 20% to test.
    a, b, ya, yb = train_test_split(uX, uy, test_size=0.2, stratify=uy, random_state=0)
    add("uci", b, yb, [""] * len(b), prob(fit((a, ya), (iX, iy)), b))

    # 2. Baseline: a model that has only seen the public data.
    old = fit((uX, uy), ([], []))
    add("holdout_public_data_only", hX, hy, htype, prob(old, hX))

    # 3. Indian messages, five-fold cross-validation.
    for tr, te in StratifiedKFold(5, shuffle=True, random_state=0).split(iX, iy):
        m = fit((uX, uy), (pick(iX, tr), pick(iy, tr)))
        add("indian_cv", pick(iX, te), pick(iy, te), pick(itype, te), prob(m, pick(iX, te)))

    # 4. New kinds of scam: hide one whole type, train on the rest, then test on it.
    for t in sorted({t for t, y in zip(itype, iy) if y}):
        te = [i for i in range(len(iX)) if itype[i] == t and iy[i]]
        tr = [i for i in range(len(iX)) if i not in te]
        m = fit((uX, uy), (pick(iX, tr), pick(iy, tr)))
        add("unseen_type", pick(iX, te), pick(iy, te), pick(itype, te), prob(m, pick(iX, te)))

    # 5. The final model, on messages kept aside.
    final = fit((uX, uy), (iX, iy))
    add("holdout", hX, hy, htype, prob(final, hX))

    (ROOT / "reports" / "predictions.json").write_text(json.dumps(
        [r for r in out if r["test"] != "uci"] + [dict(r, text="") for r in out if r["test"] == "uci"], ensure_ascii=False) + "\n", encoding="utf-8")

    vec, lr = final[0], final[1]
    words = {w: [round(float(vec.idf_[i]), 3), round(float(lr.coef_[0][i]), 3)]
             for w, i in vec.vocabulary_.items() if abs(lr.coef_[0][i]) >= 0.02}
    signals = json.loads((ROOT / "data" / "signals.json").read_text(encoding="utf-8"))
    model = {"signals": signals, "bias": round(float(lr.intercept_[0]), 4), "words": dict(sorted(words.items())),
             # Words the model knows but gives no weight; they still count towards message length.
             "neutral": {w: round(float(vec.idf_[i]), 2) for w, i in sorted(vec.vocabulary_.items()) if w not in words}}
    (ROOT / "js" / "model.js").write_text(
        "// Made by training/train.py. Do not edit by hand.\n(typeof window !== \"undefined\" ? window : globalThis).SCAM_MODEL = "
        + json.dumps(model, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    sample = hX + iX[::5]
    (ROOT / "tests" / "python_scores.json").write_text(json.dumps(
        [{"text": t, "p": round(p, 4)} for t, p in zip(sample, prob(final, sample))], ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    print(len(iX), "Indian messages,", len(hX), "kept aside,", len(uX), "public;", len(words), "weighted features")


if __name__ == "__main__":
    main()
