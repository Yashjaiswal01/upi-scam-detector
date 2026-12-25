"""python -m agent "message to check" """
import argparse
import sys

from .core import AgentError, investigate, make_client
from .prompts import VARIANTS

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m agent", description="Check a message for signs of a scam.")
    p.add_argument("message")
    p.add_argument("--variant", choices=VARIANTS, default="agent")
    a = p.parse_args()
    try:
        r = investigate(a.message, make_client(), a.variant)
    except AgentError as e:
        sys.exit(str(e))
    for t in r["trace"]:
        print(f"  tool  {t['tool']} {t['arguments'] or ''} -> {t['result']}")
    print(f"\nVerdict:  {r['verdict'].upper()} ({r['tactic']})\nWants:    {r['request']}")
    for q in r["evidence"]:
        print(f"Evidence: \"{q}\"")
    print(f"Advice:   {r['advice']}\n\n{r['turns']} turns, {r['tokens']} tokens")
