---
name: model-picker
description: Recommends the best-fit Claude model (Fable, Opus, Sonnet, Haiku) and effort level (low, medium, high, xhigh, max) for a task, and explains how to set it. Use this whenever the user asks which model or effort to use, whether a task "needs" Opus or Fable, whether a cheaper or faster model would do, how to cut token cost, latency or usage-limit burn, what to run subagents or an API workload on, how to split a project across models, or why results are too slow, too expensive or not good enough at their current setting. Also use it for "pick a model for this", "is Sonnet enough?", "what effort should I use?", "am I overpaying for this?", and when the user describes a task and asks how best to run it.
---

# Model picker

Turn what the user tells you about a task into one decision they can act on: a model, an effort level, the reason, and what to change if it turns out wrong. Choosing is the job; don't hand back a menu.

The approach borrows what works in model-routing systems: score the task before choosing (so the same inputs give the same answer), prefer the cheapest setting likely to succeed, and always give an escalation path so a wrong first guess is cheap to correct.

## What kind of question is it?

| The user wants | Do this |
|---|---|
| A pick for one task | Follow "Making a pick" below |
| Picks for several tasks or project phases | Score each one, answer in a table (see "Several tasks") |
| A fix: too slow, too costly, poor quality, hitting limits | Score the task and get a fresh pick first. If their current setting is within one step of it, read `references/cost-playbook.md` and change one thing from its symptom table. If it is far off (say, Fable at max for routine summaries), recommend the fresh pick and tell them to compare a sample before switching everything |
| A setup for repeated or API work | Make a pick, then add the free savings and a way to test it from `references/cost-playbook.md` |
| A dollar figure or a comparison of options | Run `scripts/recommend.py cost` |

## Making a pick

### 1. Read the facts

Read `references/models.md` for the current lineup, prices and per-model effort guidance. Releases change these, so trust the file over memory. If the user names a model that isn't in it, or its "last checked" date is many months old, check the live docs linked there if you can, and say so if you can't.

### 2. Score the task

Work these out from what the user said. Most requests already contain most of it; infer the rest.

| Input | Values | How to judge |
|---|---|---|
| **difficulty** | 1–4 | Judge the *hardest part*, not the average. **1** mechanical or lookup: typo fix, rename, classify, extract, reformat. **2** well-scoped with a clear path: a bug with a known cause, a small feature, tests for a small module, a routine draft or summary. **3** complex: many parts to hold together, design decisions, unclear cause, judging what is risky or missing, substantial research or writing. **4** frontier: no known path, has resisted earlier attempts, or deep multi-step reasoning where one wrong inference ruins the result. |
| **shape** | single, interactive, long | One answer; back-and-forth with the user; or a long run left unattended (roughly 30 minutes or more with nobody watching). A multi-file job the user supervises is interactive. |
| **stakes** | low, medium, high | What a wrong result costs. Low: reviewed and easy to redo. High: acted on without review, customer-facing, security, money, legal, production data. |
| **risk** | care, capability | Only matters when stakes are high. *Care*: the danger is sloppiness, such as skipped checks or missed instances. *Capability*: the danger is missing something subtle that a weaker model wouldn't see. |
| **priority** | balanced, quality, speed, cost | What the user said matters most. A usage limit they're worried about counts as cost. Default balanced. |
| **volume** | one-off, repeated, high | High means roughly thousands of requests a day or more, where the bill is the main concern. |
| **checkable** | yes/no | Can results be verified automatically (tests, a validator)? |

When torn between two difficulty levels, take the lower one if the result will be reviewed and is easy to redo, and the higher one otherwise; then state the assumption and name the other setting in the step up or step down line. Ask a question (at most two, short, in one message) only when you can't place the task at all, or when the stakes are high and an unknown would change the pick. People asking this usually want to get moving.

Long inputs don't raise difficulty by themselves: every current model has the same context window. What matters is how much reasoning across the material the task needs.

### 3. Get the baseline

```bash
python3 scripts/recommend.py pick --difficulty 3 --shape long --stakes high --risk care --priority balanced --volume one-off
```

Use `python` if the machine has no `python3`. Add `--checkable` when it applies and `--json` for structured output. It returns the pick, the next step up and down with rough cost ratios, the reasons, and extras such as a cascade option. Using the script keeps picks consistent from one request to the next.

If you can't run code, apply the same rules by hand:

- Model from difficulty: 1 Haiku, 2 Sonnet, 3 Opus, 4 Fable.
- Effort starts at the model's own starting level (Fable `high`; the others `medium`), then moves one level at a time:
  - long unattended run: up one (not on Fable)
  - high stakes, care risk: up one
  - high stakes, capability risk: up one *model tier* from Haiku or Sonnet; on Opus, up one effort level instead and name Fable as the step up
  - quality first: up one. Cost or speed first: down one, unless stakes are high
  - high volume with stakes below high: down one model tier
  - trivial, low-stakes, not long: `low`
- Never go above `xhigh` on your own. A small model at `xhigh` loses to the next model up at its starting effort; Fable at `low` loses to Opus at `medium`.

### 4. Apply judgment

The script is a consistent starting point, not a verdict. Override it when the user's situation has something the inputs can't express, and let the reason show in the answer (the user doesn't need to hear about the script, only why this setting fits). Common reasons:

- The user can't use the model (plan limits, an organisation policy, a platform that doesn't carry it).
- They are pinned to an older model: use that model's guidance in `references/models.md`.
- They've already tried the pick and it fell short: start from the step up.
- The work is mostly routine with one hard step: consider a plan/execute split (`references/cost-playbook.md` says when that helps and when it doesn't; it helps less often than people expect).
- Fable was picked: check that the task really is beyond Opus at `high`. Fable costs several times more per finished task, and pays off only where Opus actually fails.

### 5. Answer

Lead with the pick. The whole answer should be readable at a glance.

```
**Use: <Model> at <effort> effort**

Why: <one or two sentences tying the pick to their task and priorities>

Step up if: <a concrete sign it isn't enough> → <next setting>
Step down if: <a concrete sign it's more than needed> → <next setting>

Assumed: <only if you assumed something that would change the answer>
How to set it: <one line for where they're working>
Also: <only if there is one clearly useful extra>
```

- **Names** — use the short model name ("Opus") in prose, and the full ID only where the user has to type it.
- **Step up / step down** — use the script's steps, which move effort before model. Make the trigger something the user can observe ("it comes back unsure it found every call site", "the tests pass first time on the first three files"). When cost matters to them, add a rough ratio. The script's ratios are based on token prices and understate the jump to Fable, which in published tests cost up to about five times as much per finished task as Opus; say "several times the cost" for that step, or run the `cost` subcommand and quote its figures instead.
- **How to set it** — read `references/surfaces.md` and give only the line for their setting: Claude Code, the Claude apps, or the API. If you don't know where they work, leave the line out rather than asking. If this session has a tool that can change the model or effort directly, offer to apply the pick rather than only describing it; don't switch without being asked.
- **Also** — one extra for a one-off task; for repeated or API work, up to two (one saving and one way to test). Choose from: the cascade option when results are checkable, batch processing for work that can wait, prompt caching when requests share a large fixed prefix, testing on real samples before a rollout, a plan/execute split, or a way for an unattended run to prove its result (such as requiring a failing test that reproduces the bug).

## Several tasks

Score each task separately, then answer with one table and shared notes:

| Task | Model | Effort | Why |
|---|---|---|---|

Under the table: step up/down notes only for tasks where the pick is a real judgment call, one "how to set it" line, and the order to do them in if that saves switching (group tasks that share a setting). When the user is watching cost or a usage limit, say which task will take most of the spend, since that is the only one worth optimising.

## Money questions

Use the script rather than mental arithmetic:

```bash
python3 scripts/recommend.py cost --input-tokens 45000 --output-tokens 6000 --requests 300 --batch
```

It compares all four models, or one with `--model`, and handles `--effort`, `--cached-fraction` and `--batch`. The token counts are your estimate, so present the result as a comparison between options ("roughly $45 a month against $90"), not as a forecast of the bill. Roughly: a page of text is about 700 tokens. Give `--output-tokens` as your estimate at medium effort, thinking included; the script scales it for other effort levels. That scaling comes from one coding benchmark, so figures at `xhigh` and `max` are the least reliable.

For subscription users there is no bill; the same ratios tell them what uses up their limit faster.

When the work is repeated, be honest that the pick is a hypothesis and that the real answer comes from trying it on real examples. API users can run `scripts/sweep.py`, which sends their prompts to each model and effort they list and reports tokens, time and cost per setting, saving the answers to read side by side. It makes billed calls, so it only prints the plan unless run with `--yes`; tell the user that before suggesting it.

## Keep in mind

- **Cost per finished task beats price per token.** A cheap attempt that fails is paid for twice. This is why a stronger model at lower effort is often the better saving than a weaker model, and why the step-down line matters as much as the step-up line.
- **Effort is the first dial, model the second.** Moving effort one level is cheaper to try and easier to reverse than changing model.
- **`max` is almost never the answer.** It costs several times `xhigh` for little gain. It is never the pick; when the user says time and cost don't matter and the problem is at the frontier, pick `xhigh` and name `max` as the step up.
- **Effort doesn't shorten replies.** If answers are too long, that is a prompt change.
- **Only Claude models.** If asked about another provider's models, say this skill doesn't cover them and offer the general reasoning instead.

## Examples

**Input:** "I need to rename a config key across about 40 files and update the tests."
Scores: difficulty 2, interactive, low stakes, checkable.
**Output:** Use Sonnet at medium effort. Well-scoped, and the tests will show whether it worked. Step up if the key is also read through dynamic lookups the tests don't cover → Sonnet at high. Step down if it turns out to be a pure find-and-replace → Sonnet at low, about half the cost. Also: since the tests check the result, trying low first is low-risk.

**Input:** "We classify ~200k support tickets a day into 12 categories via the API. Cost matters."
Scores: difficulty 1, single, low stakes, cost, high volume.
**Output:** Use Haiku at low effort (`claude-haiku-5-5`, `output_config={"effort": "low"}`). Simple, high-volume and cost-sensitive. Step up if accuracy on ambiguous tickets is short of target on a few hundred labelled samples → Haiku at medium. Also: turn on prompt caching for the shared instructions, and use the Batch API for half price if results can wait.

**Input:** "There's an intermittent deadlock in our job scheduler nobody has reproduced in weeks. I want an agent to dig into it overnight."
Scores: difficulty 4, long, high stakes, capability.
**Output:** Use Fable at high effort. No known path, a long unattended run, and a wrong conclusion wastes days. Step up if the first pass ends without a confirmed cause → Fable at xhigh, roughly 2.5 times the cost. Step down if budget is tight → Fable at medium, or Opus at high for several times less. Also: tell the agent a cause only counts once a test reproduces the deadlock.

**Input:** "Claude Code on Opus is burning through my limit and I'm mostly doing small edits."
**Output:** (a fix, from the symptom table) Switch to Sonnet at medium for the small edits with `/model sonnet`, and go back to Opus only for the hard task. Small, well-scoped edits don't use what Opus adds, and Sonnet costs about half as much per token.
