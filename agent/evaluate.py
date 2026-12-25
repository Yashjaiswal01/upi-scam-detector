"""Compares prompt variants with the original detector.

python -m agent.evaluate --set dev         tune prompts on this
python -m agent.evaluate --set holdout     run once, when the prompts are final
python -m agent.evaluate --set injection   scams that try to give the model orders

Answers are cached, so a run stopped by a rate limit continues where it left off.
"""
import argparse
import hashlib
import json
import random
import sys
import time

from . import prompts, tools
from .core import MODEL, AgentError, APIFailure, investigate, make_client

CACHE = tools.ROOT / "agent" / "cache.jsonl"
REPORT = tools.ROOT / "reports" / "llm_results.json"


def load(name):
    if name == "holdout":
        return tools.read_tsv(tools.ROOT / "data" / "holdout_messages.tsv")
    if name == "injection":
        return tools.read_tsv(tools.ROOT / "agent" / "data" / "injection.tsv")
    rows = tools.read_tsv(tools.ROOT / "data" / "indian_messages.tsv")
    pick = random.Random(7)
    return [r for label in ("scam", "genuine") for r in pick.sample([r for r in rows if r["label"] == label], 15)]


def key(model, variant, text):
    return hashlib.sha256(json.dumps([model, prompts.VERSION, variant, text]).encode()).hexdigest()[:20]


def score(rows, answers):
    """Flagged means "scam" or "careful", the same rule as the main README."""
    flagged = [a != "genuine" for a in answers]
    scams = [f for r, f in zip(rows, flagged) if r["label"] == "scam"]
    genuine = [f for r, f in zip(rows, flagged) if r["label"] == "genuine"]
    hit, false = sum(scams), sum(genuine)
    return {"scams_flagged": hit, "scams": len(scams), "genuine_cleared": len(genuine) - false, "genuine": len(genuine),
            "f1": round(2 * hit / (hit + false + len(scams)), 3) if scams else None}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m agent.evaluate")
    p.add_argument("--set", choices=["dev", "holdout", "injection"], default="dev")
    p.add_argument("--variants", nargs="+", choices=prompts.VARIANTS, default=list(prompts.VARIANTS))
    p.add_argument("--delay", type=float, default=4, help="seconds between messages, to respect rate limits")
    p.add_argument("--show", action="store_true", help="print the mistakes")
    a = p.parse_args()

    rows = load(a.set)
    levels = {"scam": "scam", "careful": "careful", "clear": "genuine"}
    base = [levels[r["level"]] for r in tools.classify([r["text"] for r in rows])]
    results = {} if a.set == "dev" else {"original_detector": score(rows, base)}  # it was trained on the dev messages
    cache = {}
    if CACHE.exists():
        cache = {c["key"]: c for c in map(json.loads, CACHE.read_text(encoding="utf-8").splitlines())}
    client = None

    for variant in a.variants:
        got = []
        for i, r in enumerate(rows, 1):
            k = key(MODEL, variant, r["text"])
            if k not in cache:
                client = client or make_client()
                print(f"\r{variant} {i}/{len(rows)}   ", end="", file=sys.stderr, flush=True)
                try:
                    cache[k] = {"key": k, **investigate(r["text"], client, variant)}
                except APIFailure:  # stop, and carry on from the cache next time
                    raise
                except AgentError as e:  # no valid verdict counts as "careful", and is reported
                    cache[k] = {"key": k, "verdict": "careful", "failed": str(e), "tokens": 0, "turns": 0, "corrections": 0}
                with CACHE.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(cache[k], ensure_ascii=False) + "\n")
                time.sleep(a.delay)
            got.append(cache[k])
        results[variant] = {**score(rows, [g["verdict"] for g in got]), "failed": sum("failed" in g for g in got),
                            "corrections": sum(g["corrections"] for g in got),
                            "average_tokens": round(sum(g["tokens"] for g in got) / len(got))}
        if a.show:
            for r, g in zip(rows, got):
                if (g["verdict"] != "genuine") != (r["label"] == "scam"):
                    print(f"\n{variant}: said {g['verdict']}, really {r['label']}: {r['text']}")

    report = json.loads(REPORT.read_text(encoding="utf-8")) if REPORT.exists() else {}
    report[a.set] = {"model": MODEL, "prompt_version": prompts.VERSION, "results": results}
    REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(f"\n\n{a.set}, {MODEL}, prompt version {prompts.VERSION}\n")
    print("| Method | Scams flagged | Genuine cleared | F1 | Tokens per message |\n|---|---|---|---|---|")
    for name, s in results.items():
        clear = f"{s['genuine_cleared']} of {s['genuine']}" if s["genuine"] else "-"
        print(f"| {name} | {s['scams_flagged']} of {s['scams']} | {clear} | {s['f1'] if s['genuine'] else '-'} | {s.get('average_tokens', '-')} |")


if __name__ == "__main__":
    try:
        main()
    except AgentError as e:
        sys.exit(str(e))
