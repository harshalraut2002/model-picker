# Claude models and effort — reference

Last checked against the official docs: 2026-12-26. Model lineups and prices change; if this is stale, check the links at the bottom.

The prices and starting effort levels here are duplicated in `scripts/models.json`, which the scripts read. When updating one, update the other.

## Current lineup

| | Fable 5.2 | Opus 5.6 | Sonnet 5.6 | Haiku 5.5 |
|---|---|---|---|---|
| Built for | Demanding reasoning, long-horizon agentic work | Long-running agentic coding and knowledge work | Best mix of speed and intelligence | High-volume, latency-sensitive work (classification, extraction, routing) |
| API model ID | `claude-fable-5-2` | `claude-opus-5-6` | `claude-sonnet-5-6` | `claude-haiku-5-5` |
| Relative speed | Moderate | Moderate | Fast | Fastest |
| Price per million tokens (input / output) | $8 / $40 | $4 / $20 | $2 / $10 | from $0.10 / $0.50 |
| Default effort (API) | `high` | `medium` | `medium` | `medium` |
| Context window / max output | 1M / 128K | 1M / 128K | 1M / 128K | 1M / 128K |

Price ratios worth remembering: each step down from Fable → Opus → Sonnet halves the per-token price; Haiku is roughly 20x cheaper than Sonnet. Batch API requests are 50% off. Higher effort means more output tokens, so effort moves cost as well as the model does.

Per-token price is not cost per finished task. In Anthropic's published coding tests, Opus at `low` cost about the same per solved task as Sonnet at its default, and Fable cost about five times as much per solved task as Opus where both succeeded. See `cost-playbook.md`.

Claude Mythos 5.2 (`claude-mythos-5-2`) has the same capabilities as Fable 5.2 but is only available to verified organizations; don't recommend it unless the user says they have access.

Official guidance: if unsure, start with Opus 5.6. Move to Fable 5.2 for demanding reasoning and long-horizon agentic work, or when Opus at higher effort still falls short.

## Effort levels

All four current models support all five levels.

| Level | What it means | Typical use |
|---|---|---|
| `low` | Most efficient; noticeable token savings, some capability loss | Simple or speed-sensitive tasks, narrow subagents |
| `medium` | Balanced | Everyday and agentic work needing a balance of speed, cost, quality |
| `high` | Spends what the task needs for excellent results | Complex reasoning, difficult coding, agentic tasks |
| `xhigh` | Extended capability for long-horizon work | Agentic/coding runs over ~30 minutes with very large token budgets |
| `max` | No constraint on token spend | Deepest possible reasoning; rarely worth the cost |

Effort affects everything the model outputs: thinking, text, and tool calls. Lower effort means fewer, terser tool calls and less self-checking. It is a behavioural signal, not a hard token cap. It does not reliably change reply length — ask for shorter replies in the prompt instead.

## Recommended starting effort per model

- **Fable 5.2** — start at `high`. Most of the capability gain is already there. `xhigh` for the hardest long-running coding/agentic work where it measurably helps. `medium`/`low` where quality holds. `max` only to measure the ceiling or when time and tokens don't matter; it is slower and costlier than `xhigh`, often for a small gain.
- **Opus 5.6** — start at `medium`. `low` where quality holds; higher where the quality gain is worth the cost.
- **Sonnet 5.6** — start at `medium`. At `low` it checks its work less. If `medium` isn't enough, try `high` and `xhigh` before `max`, which can burn many more tokens for no gain.
- **Haiku 5.5** — start at `medium` for most work including agentic coding. `low` for chat, short tool tasks, and simple high-volume requests (in long agent prompts it is more likely to skip a search or stop early at `low`). `high` for knowledge work, longer agent tasks, strict instruction-following. At `xhigh`/`max`, compare against Sonnet 5.6 instead.

## Setting it in the API

```python
client.messages.create(
    model="claude-opus-5-6",
    max_tokens=16000,
    output_config={"effort": "medium"},
    messages=[...],
)
```

- Set effort explicitly; defaults differ between models.
- Thinking counts toward `max_tokens`. At `high` and above leave plenty of room (64K is a reasonable start at `xhigh`/`max`; 128K for agentic coding) and stream the response.
- Changing top-level effort between requests in one conversation can invalidate the prompt cache; pick a level and hold it, or use per-message effort where supported.

## Older models (only if the user is pinned to one)

Effort is calibrated differently per generation, so don't carry a setting across models.

- Fable 5.1 / Fable 5, Opus 5, Sonnet 5.5 / Sonnet 5: default `high`; start there.
- Opus 5.5: default `medium`; start there.
- Opus 4.8 / 4.7: default `high`; start at `xhigh` for coding and agentic work.
- Sonnet 4.6: default `high`, but `medium` is the recommended setting for most work.
- Haiku 4.5: does not support the effort setting.

## Live sources

- Choosing a model: https://platform.claude.com/docs/en/about-claude/models/choosing-a-model
- Models overview and prices: https://platform.claude.com/docs/en/models/overview
- Effort: https://platform.claude.com/docs/en/build-with-claude/effort
