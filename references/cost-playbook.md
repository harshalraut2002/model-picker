# Cost and quality playbook

Read this when the user's question is about spending less, going faster, fixing poor results, running at volume, or combining models. The figures are Anthropic's own published measurements (checked 2026-12-26), mostly on the previous model generation. They show direction and rough size, not guarantees; say so when you quote one.

## Contents
- The one idea to carry
- Symptom → what to change
- Levers in the order to try them
- Effort: what each level buys
- Run cheap, re-run failures (cascade)
- Combining models: when it helps and when it doesn't
- Measuring on the user's own work

## The one idea to carry

Compare options on **cost per finished task**, not price per token. A failed attempt is still billed, then retried, then cleaned up after. Two published results make the point:

- Opus at `low` cost about the same per solved coding task as Sonnet at its default, with about the same success rate, despite twice the token price.
- Fable cost roughly five times as much per solved task as Opus on a coding benchmark where both solved about the same share. Fable pays off where Opus actually fails, not where Opus already succeeds.

So the cheapest-looking model is not always the cheapest outcome, and the strongest model is not automatically the safest spend.

## Symptom → what to change

| The user says | First move | If that isn't enough |
|---|---|---|
| "It costs too much, quality is fine" | Lower effort one level on the same model | Then try one tier down at its starting effort |
| "Quality isn't good enough" | If effort was lowered, restore it; otherwise raise effort one level | Next tier up at its starting effort |
| "It's too slow" | Lower effort one level (large speedups at `low`) | Smaller model; or fast mode if they will pay for speed |
| "It misses steps / stops early / skips checks" | Raise effort one level; `low` skips verification | Add an explicit checklist to the prompt |
| "It overthinks or does more than I asked" | Lower effort one level | Scope the task more tightly in the prompt |
| "Answers are too long" | Ask for shorter answers in the prompt; effort barely changes reply length | — |
| "It gets cut off mid-answer" | Raise `max_tokens`; thinking counts toward it | — |
| "I keep hitting my usage limit" | Use a smaller model for routine tasks; keep the strong one for the hard task | Lower effort on routine work; start fresh sessions for unrelated tasks |
| "Hard in a few spots, routine otherwise" | One strong model at lower effort | Plan/execute split (see below) |
| "Thousands of similar requests" | Haiku first, tested on real samples; caching and batch | Cascade if results are checkable |

## Levers in the order to try them

The first four cost nothing in quality. Suggest them before trading quality away, whenever the user runs repeated or API work.

1. **Prompt caching** — usually the largest saving for agents and repeated prompts with a shared prefix. Measured: cost cut several-fold on agent loops.
2. **Trim input** — drop unused tool definitions and data that doesn't need to be in the prompt.
3. **Batch API** — 50% off for work that can wait up to 24 hours.
4. **Ask for shorter output** in the prompt where long answers aren't needed.
5. **Lower effort** on the current model. Measured on long coding tasks: `medium` about 30–50% cheaper than `high`; `low` about two thirds cheaper. Quality loss ranges from negligible to severe depending on the task, so it must be checked.
6. **Run cheap, re-run failures** when results are checkable (next section).
7. **Change model tier.**
8. **Combine models** — narrowest win; last.

## Effort: what each level buys

One published sweep (Opus, long coding tasks), cost per task and share solved:

| Effort | Solved | Cost relative to medium |
|---|---|---|
| low | 87% | about 0.5x |
| medium | 93% | 1x |
| high | 95% | about 1.4x |
| xhigh | 97% | about 3.5x |

Reading it: `low` to `medium` is a large quality step for little money; `high` to `xhigh` is a small quality step for a lot. `max` typically costs several times `xhigh` for little or nothing. On some task types the drop at `low` is far larger (one defect-finding test lost 34 points), on others almost nothing. This is why effort must be tested on the user's own tasks when the work is repeated.

Lower effort is also faster: in published tests, `low` took 30–84% less time than `medium`.

## Run cheap, re-run failures (cascade)

When a result can be checked automatically (tests pass, schema validates, a verifier agrees):

1. Run everything at `low`.
2. Re-run only the failures at `high`.

Measured: about 40% cheaper than running everything at `high`, with the same or slightly better pass rate.

Two conditions. The check must be trustworthy, because a checker that passes bad work lets failures through. And failed items take two runs of wall-clock time. Recommend this for the saving, not for a quality lift.

Without an automatic check, the human version still works for one-off tasks: start one step lower than you think you need, and move up the ladder only if the result disappoints. That is what the "step up if" line in a recommendation is for.

## Combining models: when it helps and when it doesn't

Tune one model before adding a second. Most workloads end at "one model, right effort". A pairing has to beat that model's whole effort curve to be worth its complexity.

| Pattern | What it is | Helps when | Doesn't help when |
|---|---|---|---|
| **Plan / execute** | Strong model writes the plan, cheaper model carries it out (Claude Code: `opusplan`) | The hard part is deciding what to do; execution is routine and reviewable | The difficulty is spread through the execution itself |
| **Orchestrator + workers** | Strong model splits the work and hands parts to cheaper subagents | Work fans out into independent pieces, especially more than fits one context window. Measured: about a third cheaper at similar quality | One dependent chain of steps, or work that fits in one context. There the strong model alone at lower effort did better in every published case |
| **Advisor** | Cheaper model runs the task and consults a stronger one on hard decisions | The cheaper model stalls only at a few decision points and does consult | Most cases measured: small or no gain for about twice the cost, because the executor rarely asked |

Default advice: don't recommend an advisor setup unless the user asks about it. Recommend plan/execute or orchestrator only when the work has the shape in the "helps when" column.

## Measuring on the user's own work

For anything run repeatedly, a recommendation is a hypothesis. The test:

1. Collect 10–20 real examples, weighted toward the hard ones, since the hardest tenth of tasks decides the bill.
2. Decide what "good" means for each (a check, or simply reading the answers).
3. Run two or three settings: the pick, one step down, and one step up. `scripts/sweep.py` does this for API users and reports tokens, time and cost per setting.
4. Choose the cheapest setting whose results are acceptable. Single runs vary, so repeat each at least three times before trusting a small difference.

Source: https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence
