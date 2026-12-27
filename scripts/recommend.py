#!/usr/bin/env python3
"""Model picker engine: turn scored task inputs into a model + effort pick.

Standard library only. Three subcommands:

  pick    scored inputs -> recommended model and effort, with a step-up /
          step-down ladder and a rough relative cost for each rung
  cost    token counts -> dollar estimate, for one model or all four
  models  print the current lineup from models.json

The rules here are a consistent starting point, not a verdict. The caller
(Claude, reading SKILL.md) may override the pick, and says why when it does.
"""

import argparse
import json
import sys
from pathlib import Path

DATA = json.loads((Path(__file__).parent / "models.json").read_text())
TIERS = DATA["tiers"]
EFFORTS = DATA["efforts"]
MODELS = DATA["models"]
EFFORT_MULT = DATA["effort_cost_multiplier"]


def clamp(value, low, high):
    return max(low, min(high, value))


def cost_index(tier, effort):
    """Rough cost per task relative to Opus at medium effort (= 1.0)."""
    base = MODELS["opus"]["output_per_mtok"]
    return MODELS[tier]["output_per_mtok"] / base * EFFORT_MULT[effort]


def rung(tier, effort):
    return {
        "model": MODELS[tier]["name"],
        "model_id": MODELS[tier]["id"],
        "tier": tier,
        "effort": effort,
        "rough_cost_index": round(cost_index(tier, effort), 3),
    }


def pick(a):
    reasons = []

    # 1. Model tier comes from how hard the hardest part is.
    tier = a.difficulty - 1
    reasons.append(
        f"Difficulty {a.difficulty} of 4 starts at {MODELS[TIERS[tier]]['name']}."
    )

    bump = 0  # effort steps relative to the chosen model's starting level

    # 2. Long unattended runs compound small mistakes.
    if a.shape == "long" and TIERS[tier] != "fable":
        bump += 1
        reasons.append("Long unattended run: one effort level up, since mistakes compound.")

    # 3. Stakes: buy reliability one step at a time.
    if a.stakes == "high":
        current = TIERS[tier]
        if current == "fable":
            reasons.append(
                "High stakes: Fable already starts at high effort, so stakes alone add no further step."
            )
        elif a.risk == "capability" and current in ("haiku", "sonnet"):
            tier += 1
            reasons.append(
                "High stakes and the risk is missing something subtle: one model tier up."
            )
        elif a.risk == "capability":
            bump += 1
            reasons.append(
                "High stakes and the risk is missing something subtle: Opus one effort level up. "
                "Fable is the next step, at several times the cost per task, so try this first."
            )
        else:
            bump += 1
            reasons.append(
                "High stakes and the risk is carelessness: one effort level up (cheaper than a tier)."
            )

    # 4. Priority.
    if a.priority == "quality":
        bump += 1
        reasons.append("Quality first: one effort level up.")
    elif a.priority in ("cost", "speed"):
        if a.stakes == "high":
            reasons.append(
                f"{a.priority.capitalize()} matters, but a wrong answer costs more here; "
                "save elsewhere (caching, batch, shorter replies) instead of lowering quality."
            )
        else:
            bump -= 1
            reasons.append(
                f"{a.priority.capitalize()} first: one effort level down "
                "(lower effort is the cheapest dial and is also faster)."
            )

    # 5. Volume: at scale the bill dominates.
    if a.volume == "high" and a.stakes != "high" and tier > 0 and a.difficulty <= 3:
        tier -= 1
        if a.priority in ("cost", "speed") and a.difficulty > 1:
            # One downgrade at a time: a smaller model at low effort skips checks on long inputs.
            bump += 1
            reasons = [x for x in reasons if not x.startswith(("Cost first", "Speed first"))]
            reasons.append(
                "The smaller model is already the saving; effort stays at its starting level "
                "so quality has a fair test."
            )
        reasons.append(
            "High volume: start one tier down and confirm on real samples before committing."
        )

    # 6. Trivial work never needs more than low effort on the smallest model.
    trivial = a.difficulty == 1 and a.stakes == "low" and a.shape != "long"
    if trivial and a.priority != "quality":
        bump = -1
        reasons = [x for x in reasons if not x.startswith(("Cost first", "Speed first"))]
        reasons.append("Trivial, low-stakes work: low effort is enough.")

    name = TIERS[tier]
    start = EFFORTS.index(MODELS[name]["start_effort"])
    effort = clamp(start + clamp(bump, -1, 2), 0, EFFORTS.index("xhigh"))

    # 7. Sanity checks on odd pairs.
    if name in ("haiku", "sonnet") and EFFORTS[effort] == "xhigh":
        tier += 1
        name = TIERS[tier]
        effort = EFFORTS.index("high") if name == "opus" else EFFORTS.index(MODELS[name]["start_effort"])
        reasons.append(
            f"A small model at xhigh is poor value; {MODELS[name]['name']} at "
            f"{EFFORTS[effort]} does better for similar money."
        )
    if name == "fable" and EFFORTS[effort] == "low":
        name, tier = "opus", TIERS.index("opus")
        effort = EFFORTS.index("medium")
        reasons.append("The top model at low effort is poor value; Opus at medium fits better.")

    chosen = rung(name, EFFORTS[effort])

    # Ladder: the next move in each direction. Effort first, then tier.
    level = EFFORTS[effort]
    if name == "fable":
        up = rung(name, "max" if level == "xhigh" else EFFORTS[effort + 1])
    elif level in ("low", "medium"):
        up = rung(name, EFFORTS[effort + 1])
    elif name == "opus" and level == "high" and (
        a.shape == "long" or (a.stakes == "high" and a.risk == "care")
    ):
        # More effort is the natural next step when the danger is thoroughness, not ability.
        up = rung(name, "xhigh")
    else:
        up_name = TIERS[tier + 1]
        up = rung(up_name, MODELS[up_name]["start_effort"])

    if effort > 0 and not (name == "fable" and EFFORTS[effort] == "medium"):
        down = rung(name, EFFORTS[effort - 1])
    elif tier > 0:
        down_name = TIERS[tier - 1]
        down = rung(down_name, MODELS[down_name]["start_effort"])
    else:
        down = None

    result = {
        "pick": chosen,
        "step_up": up,
        "step_down": down,
        "reasons": reasons,
        "notes": [],
    }

    # Cascade: when output can be checked automatically, run low and re-run failures.
    if a.checkable and a.volume != "one-off" and EFFORTS[effort] in ("medium", "high"):
        result["cascade"] = {
            "first_pass": rung(name, "low"),
            "rerun_failures_at": rung(name, "high"),
            "why": "Outputs can be checked automatically, so run everything at low effort and "
            "re-run only the failures at high. Anthropic measured about 40% lower cost than "
            "running everything at high, at the same pass rate.",
        }
    if a.volume != "one-off":
        result["notes"].append(
            "Repeated work: use the Batch API (50% off) for anything that can wait up to 24 hours, "
            "and prompt caching if requests share a large fixed prefix (instructions, tools, "
            "reference text). Neither affects quality."
        )
        result["notes"].append(
            "Confirm the pick on 10-20 real samples; compare cost per completed task, not per token."
        )
    if a.checkable and a.volume == "one-off" and EFFORTS[effort] != "low":
        result["notes"].append(
            "The result can be checked, so trying the step-down setting first is low-risk: "
            "if the check fails, re-run at the pick."
        )
    if a.priority == "speed":
        result["notes"].append(
            "If it is still too slow, fast mode gives up to 2.5x output speed at a higher "
            "price on the models that support it."
        )
    if chosen["tier"] == "fable":
        result["notes"].append(
            "Fable costs several times more per task than Opus; if Opus at high has not "
            "been tried on this work, that is the cheaper experiment."
        )
    return result


def render_pick(r):
    p = r["pick"]
    lines = [f"PICK: {p['model']} at {p['effort']} effort  (id: {p['model_id']})", "", "Why:"]
    lines += [f"  - {x}" for x in r["reasons"]]
    lines.append("")
    def ratio(step):
        text = f"~{step['rough_cost_index'] / p['rough_cost_index']:.1f}x the cost"
        if step["tier"] != p["tier"]:
            text += " by token price"
            if "fable" in (step["tier"], p["tier"]):
                text += "; published per-task gaps between Opus and Fable were larger, up to ~5x"
        return text

    u = r["step_up"]
    lines.append(f"Step up:   {u['model']} at {u['effort']}  ({ratio(u)})")
    d = r["step_down"]
    if d:
        lines.append(f"Step down: {d['model']} at {d['effort']}  ({ratio(d)})")
    else:
        lines.append("Step down: none; this is already the cheapest setting.")
    if "cascade" in r:
        c = r["cascade"]
        lines += ["", f"Cascade option: first pass at {c['first_pass']['effort']}, "
                  f"re-run failures at {c['rerun_failures_at']['effort']}.", f"  {c['why']}"]
    if r["notes"]:
        lines += ["", "Notes:"] + [f"  - {n}" for n in r["notes"]]
    lines += ["", "Cost ratios are rough. For a figure to quote, run the cost subcommand with token estimates."]
    return "\n".join(lines)


def request_cost(tier, input_tokens, output_tokens, cached_fraction, batch):
    m = MODELS[tier]
    cached = input_tokens * cached_fraction
    fresh = input_tokens - cached
    dollars = (
        fresh * m["input_per_mtok"]
        + cached * m["input_per_mtok"] * m["cache_read_multiplier"]
        + output_tokens * m["output_per_mtok"]
    ) / 1_000_000
    return dollars * (0.5 if batch else 1.0)


def cost(a):
    tiers = TIERS if a.model == "all" else [a.model]
    rows = []
    for t in tiers:
        # --output-tokens is the estimate at medium effort for every model, so that
        # models are compared on equal footing. Effort mostly changes output
        # (thinking) tokens, so scale output only.
        mult = EFFORT_MULT[a.effort or MODELS[t]["start_effort"]]
        per = request_cost(t, a.input_tokens, a.output_tokens * mult, a.cached_fraction, a.batch)
        rows.append({
            "model": MODELS[t]["name"],
            "effort": a.effort or MODELS[t]["start_effort"],
            "per_request_usd": round(per, 6),
            "total_usd": round(per * a.requests, 2),
        })
    return {
        "requests": a.requests,
        "input_tokens": a.input_tokens,
        "output_tokens_at_medium_effort": a.output_tokens,
        "cached_fraction": a.cached_fraction,
        "batch": a.batch,
        "estimates": rows,
        "caveat": "List prices as of " + DATA["last_checked"] + ". Output tokens include thinking, "
        "which you are estimating; a stronger model may finish in fewer tokens. "
        "Effort scaling comes from one coding benchmark and is least reliable at xhigh and max. "
        "Haiku's long prompts are billed above its base rate. "
        "Use this to compare options, not to forecast a bill.",
    }


def render_cost(r):
    lines = [f"{r['requests']:,} request(s), {r['input_tokens']:,} input + "
             f"{r['output_tokens_at_medium_effort']:,} output tokens (at medium effort) each"
             + (f", {r['cached_fraction']:.0%} of input cached" if r["cached_fraction"] else "")
             + (", Batch API" if r["batch"] else ""), ""]
    lines.append(f"{'Model':<20}{'Effort':<9}{'Per request':>14}{'Total':>14}")
    for e in r["estimates"]:
        lines.append(f"{e['model']:<20}{e['effort']:<9}{'$' + format(e['per_request_usd'], ',.4f'):>14}"
                     f"{'$' + format(e['total_usd'], ',.2f'):>14}")
    lines += ["", r["caveat"]]
    return "\n".join(lines)


def render_models():
    lines = [f"Lineup as of {DATA['last_checked']} ({DATA['source']})", "",
             f"{'Model':<20}{'ID':<20}{'In $/MTok':>10}{'Out $/MTok':>12}  {'Start effort':<13}{'Speed'}"]
    for t in TIERS:
        m = MODELS[t]
        lines.append(f"{m['name']:<20}{m['id']:<20}{m['input_per_mtok']:>10.2f}{m['output_per_mtok']:>12.2f}"
                     f"  {m['start_effort']:<13}{m['speed']}")
    return "\n".join(lines)


def fraction(text):
    value = float(text)
    if not 0 <= value <= 1:
        raise argparse.ArgumentTypeError("must be between 0 and 1")
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("pick", help="recommend a model and effort from scored inputs")
    p.add_argument("--difficulty", type=int, choices=[1, 2, 3, 4], required=True,
                   help="hardest part of the task: 1 trivial, 2 well-scoped, 3 complex, 4 frontier")
    p.add_argument("--shape", choices=["single", "interactive", "long"], default="interactive",
                   help="one answer, back-and-forth, or a long unattended run")
    p.add_argument("--stakes", choices=["low", "medium", "high"], default="medium",
                   help="cost of a wrong result")
    p.add_argument("--risk", choices=["care", "capability"], default="care",
                   help="for high stakes: is the danger sloppiness, or missing something subtle")
    p.add_argument("--priority", choices=["balanced", "quality", "speed", "cost"], default="balanced")
    p.add_argument("--volume", choices=["one-off", "repeated", "high"], default="one-off",
                   help="high = roughly thousands of requests a day or more")
    p.add_argument("--checkable", action="store_true",
                   help="results can be verified automatically (tests, a validator)")
    p.add_argument("--json", action="store_true")

    c = sub.add_parser("cost", help="estimate dollars from token counts")
    c.add_argument("--model", choices=TIERS + ["all"], default="all")
    c.add_argument("--effort", choices=EFFORTS, help="same level for every model; default is each model's starting level")
    c.add_argument("--input-tokens", type=int, required=True, help="per request")
    c.add_argument("--output-tokens", type=int, required=True,
                   help="per request at medium effort, thinking included; scaled for other effort levels")
    c.add_argument("--requests", type=int, default=1)
    c.add_argument("--cached-fraction", type=fraction, default=0.0,
                   help="share of input read from the prompt cache, 0 to 1")
    c.add_argument("--batch", action="store_true", help="apply the 50%% Batch API discount")
    c.add_argument("--json", action="store_true")

    sub.add_parser("models", help="print the current lineup")

    args = parser.parse_args(argv)
    if args.command == "pick":
        out = pick(args)
        print(json.dumps(out, indent=2) if args.json else render_pick(out))
    elif args.command == "cost":
        out = cost(args)
        print(json.dumps(out, indent=2) if args.json else render_cost(out))
    else:
        print(render_models())
    return 0


if __name__ == "__main__":
    sys.exit(main())
