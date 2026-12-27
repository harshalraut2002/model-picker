# model-picker

A Claude skill that recommends which Claude model and effort level to use for a task.

You describe the task. The skill answers with one pick (for example "Opus at high effort"), the reason, when to step up or down, and how to set it in the place you are working.

## What it does

- **Single pick:** one model and one effort level for a task, with the signs that mean you should step up or down.
- **Several tasks:** a table with a pick for each task, and which one will use most of your budget.
- **Fixes:** what to change when results are too slow, too expensive or not good enough.
- **Cost estimates:** dollar figures for a workload across models, including caching and batch discounts.
- **Measurement:** a script that runs your own prompts across models and effort levels so you can compare.

The skill recommends. It does not switch the model for you.

## Install

**Claude Code**

```bash
git clone https://github.com/harshalraut2002/model-picker ~/.claude/skills/model-picker
```

Start a new session afterwards. To update later, run `git pull` in that folder.

**Claude apps (claude.ai, desktop)**

1. On this page choose **Code → Download ZIP**.
2. In Claude open **Settings → Capabilities → Skills** and upload the ZIP. Code execution must be turned on.

## Use

Ask in plain words, for example:

- "Which model should I use to refactor our auth module?"
- "Is Sonnet enough for summarising 4,000 support tickets a night?"
- "My agent runs on Fable at max effort and costs too much. What should I change?"

## What is inside

| Path | Purpose |
| --- | --- |
| `SKILL.md` | The instructions Claude follows |
| `references/models.md` | Model lineup, prices and effort levels |
| `references/surfaces.md` | How to set model and effort in Claude Code, the apps and the API |
| `references/cost-playbook.md` | Ways to cut cost, in the order to try them |
| `scripts/recommend.py` | Scores a task and returns a pick, or estimates cost |
| `scripts/sweep.py` | Runs your prompts across models and efforts (makes billed API calls, only with `--yes`) |
| `scripts/models.json` | Prices and defaults used by the scripts |
| `evals/` | Five test cases with graders |

The scripts need Python 3 and nothing else, except `sweep.py`, which needs the `anthropic` package and an API key.

```bash
python3 scripts/recommend.py pick --difficulty 3 --shape long --stakes high --risk care --priority balanced --volume one-off
```

```bash
python3 scripts/recommend.py cost --model all --input-tokens 8000 --output-tokens 1500 --requests 4000
```

## Keeping it current

Model names and prices were last checked on 26 December 2026. They change. When they do, update both `references/models.md` and `scripts/models.json`.

The cost ratios come from Anthropic's published benchmarks, most of them run on the previous model generation. Treat them as a starting point and measure on your own work with `sweep.py`.

## Licence

MIT. See [LICENSE](LICENSE).
