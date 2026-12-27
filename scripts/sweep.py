#!/usr/bin/env python3
"""Measure model and effort settings on your own prompts.

Sends each prompt to every model x effort combination you list, then prints
output tokens, thinking tokens, seconds and dollars for each, and saves every
answer so you can read them side by side. Reading the answers is the point:
the numbers tell you what a setting costs, only the answers tell you whether
it is good enough.

This makes real, billed API calls. Without --yes it only prints the plan.

Needs:  pip install anthropic   and   ANTHROPIC_API_KEY in the environment.

Examples:
  python sweep.py --prompts prompts/ --models sonnet,opus --efforts low,medium,high
  python sweep.py --prompts task.txt --models opus --efforts low,medium,high --repeats 3 --yes
"""

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

DATA = json.loads((Path(__file__).parent / "models.json").read_text())
MODELS = DATA["models"]


def load_prompts(path):
    p = Path(path)
    if p.is_dir():
        files = sorted(f for f in p.iterdir() if f.suffix in (".txt", ".md") and f.is_file())
    else:
        files = [p]
    if not files:
        sys.exit(f"No .txt or .md prompt files found at {path}")
    return [(f.stem, f.read_text()) for f in files]


def dollars(tier, usage):
    m = MODELS[tier]
    cache_read = getattr(usage, "cache_read_input_tokens", 0) or 0
    cache_write = getattr(usage, "cache_creation_input_tokens", 0) or 0
    return (
        usage.input_tokens * m["input_per_mtok"]
        + cache_write * m["input_per_mtok"] * 1.25
        + cache_read * m["input_per_mtok"] * m["cache_read_multiplier"]
        + usage.output_tokens * m["output_per_mtok"]
    ) / 1_000_000


def run_one(client, tier, effort, prompt, system, max_tokens):
    kwargs = dict(
        model=MODELS[tier]["id"],
        max_tokens=max_tokens,
        output_config={"effort": effort},
        messages=[{"role": "user", "content": prompt}],
    )
    if system:
        kwargs["system"] = system
    started = time.monotonic()
    # Stream so that long, high-effort responses do not hit request timeouts.
    with client.messages.stream(**kwargs) as stream:
        response = stream.get_final_message()
    seconds = time.monotonic() - started
    details = getattr(response.usage, "output_tokens_details", None)
    thinking = getattr(details, "thinking_tokens", 0) if details else 0
    text = "".join(b.text for b in response.content if b.type == "text")
    return {
        "output_tokens": response.usage.output_tokens,
        "thinking_tokens": thinking or 0,
        "seconds": seconds,
        "usd": dollars(tier, response.usage),
        "stop_reason": response.stop_reason,
        "text": text,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prompts", required=True, help="a prompt file, or a folder of .txt/.md prompt files")
    ap.add_argument("--models", default="sonnet,opus", help="comma-separated: " + ",".join(DATA["tiers"]))
    ap.add_argument("--efforts", default="low,medium,high", help="comma-separated: " + ",".join(DATA["efforts"]))
    ap.add_argument("--system", help="file holding a system prompt to use for every call")
    ap.add_argument("--repeats", type=int, default=1, help="runs per combination; use 3+ since single runs vary")
    ap.add_argument("--max-tokens", type=int, default=32000, help="thinking counts toward this, so keep it large")
    ap.add_argument("--out", default="sweep-results", help="folder for saved answers and results.json")
    ap.add_argument("--yes", action="store_true", help="actually make the calls")
    args = ap.parse_args()

    tiers = [t.strip() for t in args.models.split(",") if t.strip()]
    efforts = [e.strip() for e in args.efforts.split(",") if e.strip()]
    for t in tiers:
        if t not in MODELS:
            sys.exit(f"Unknown model '{t}'. Choose from: {', '.join(DATA['tiers'])}")
    for e in efforts:
        if e not in DATA["efforts"]:
            sys.exit(f"Unknown effort '{e}'. Choose from: {', '.join(DATA['efforts'])}")

    prompts = load_prompts(args.prompts)
    system = Path(args.system).read_text() if args.system else None
    calls = len(prompts) * len(tiers) * len(efforts) * args.repeats

    print(f"Plan: {len(prompts)} prompt(s) x {len(tiers)} model(s) x {len(efforts)} effort level(s) "
          f"x {args.repeats} repeat(s) = {calls} billed API call(s)")
    print(f"  models:  {', '.join(MODELS[t]['name'] for t in tiers)}")
    print(f"  efforts: {', '.join(efforts)}")
    if not args.yes:
        print("\nNothing was sent. Add --yes to run it.")
        return 0

    try:
        import anthropic
    except ImportError:
        sys.exit("The anthropic package is missing. Install it with: pip install anthropic")
    client = anthropic.Anthropic()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, prompt in prompts:
        for tier in tiers:
            for effort in efforts:
                runs = []
                for i in range(args.repeats):
                    try:
                        r = run_one(client, tier, effort, prompt, system, args.max_tokens)
                    except Exception as exc:  # keep going; one failure should not lose the sweep
                        print(f"  failed: {name} / {tier} / {effort}: {exc}", file=sys.stderr)
                        continue
                    (out / f"{name}__{tier}__{effort}__{i + 1}.md").write_text(r.pop("text"))
                    runs.append(r)
                    print(f"  done: {name} / {tier} / {effort} / run {i + 1}")
                if runs:
                    rows.append({
                        "prompt": name, "model": tier, "effort": effort, "runs": len(runs),
                        "output_tokens": statistics.mean(r["output_tokens"] for r in runs),
                        "thinking_tokens": statistics.mean(r["thinking_tokens"] for r in runs),
                        "seconds": statistics.mean(r["seconds"] for r in runs),
                        "usd": statistics.mean(r["usd"] for r in runs),
                        "cut_off": sum(r["stop_reason"] == "max_tokens" for r in runs),
                    })

    (out / "results.json").write_text(json.dumps(rows, indent=2))
    print(f"\n{'Prompt':<22}{'Model':<8}{'Effort':<8}{'Output':>9}{'Thinking':>10}{'Seconds':>9}{'Cost':>10}")
    for r in rows:
        flag = "  (cut off at max_tokens)" if r["cut_off"] else ""
        print(f"{r['prompt'][:21]:<22}{r['model']:<8}{r['effort']:<8}{r['output_tokens']:>9.0f}"
              f"{r['thinking_tokens']:>10.0f}{r['seconds']:>9.1f}{'$' + format(r['usd'], '.4f'):>10}{flag}")
    print(f"\nAnswers saved in {out}/ (one file per run). Read them before choosing: "
          "pick the cheapest setting whose answers you would accept.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
