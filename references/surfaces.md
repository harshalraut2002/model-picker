# How to set model and effort, by where the user works

Checked against the official docs on 2026-12-26. Give the user only the lines for their setting.

## Contents
- Claude Code (session, defaults, plan/execute split, subagents, skills, fast mode)
- Claude apps
- Claude API and SDKs
- Managed Agents
- Sources

## Claude Code

**This session**
- Model: `/model <name>` switches at once (`/model opus`, `/model sonnet`, `/model haiku`, `/model fable`, or a full ID such as `claude-opus-5-6`). `/model` alone opens a picker.
- Effort: `/effort <level>` (`low`, `medium`, `high`, `xhigh`, `max`). `/effort` alone opens a slider; `/effort auto` clears the setting. The `/model` picker has the same slider.

**Defaults for new sessions**
- At launch: `claude --model opus --effort high`
- `settings.json`: `"model": "opus"` and `"effortLevel": "high"` (`max` is not accepted in settings; set it per session).
- Environment: `ANTHROPIC_MODEL`, `CLAUDE_CODE_EFFORT_LEVEL`.

**Plan with a strong model, execute with a cheaper one**
- `/model opusplan` uses Opus while in plan mode and Sonnet for execution. Good when the hard part is deciding what to do and the rest is routine. Use `opusplan[1m]` if the 1M context window is needed.

**Subagents** (files in `.claude/agents/*.md`)
- Frontmatter `model:` accepts `haiku`, `sonnet`, `opus`, `fable`, a full ID, or `inherit`.
- Frontmatter `effort:` accepts `low` through `max`.
- Without those, a subagent uses `CLAUDE_CODE_SUBAGENT_MODEL` if set, otherwise the main session's model. `CLAUDE_CODE_SUBAGENT_EFFORT` sets effort for subagents that don't declare one.
- Typical assignment: search and file-reading helpers on Haiku at low or medium; implementation helpers on Sonnet at medium; reviewers and planners on Opus.

**Skills**
- A SKILL.md can carry `model:` and `effort:` in its frontmatter, applied for the turn that runs it. Claude Code only: uploading a skill with those fields to claude.ai or the Skills API is rejected.

**Fast mode**
- `/fast` runs a supported model at up to 2.5x output speed for a higher price, same quality. Supported models change; at the time of checking it covered Fable 5.2 and some Opus versions, not Opus 5.6. Suggest it only when speed is the stated priority, and tell the user to confirm it is offered for their model.

## Claude apps (claude.ai, desktop, mobile)

- Model: the model menu next to the message box. Which models appear depends on the user's plan.
- Effort or thinking depth: where the app offers a control it sits in the same menu. If the user can't see one, the model choice is their main dial; say that rather than inventing a setting.
- On subscription plans the cost of a stronger model or higher effort shows up as usage limits reached sooner, not as a bill. The rough cost ratios still tell the user what burns their limit faster.

## Claude API and SDKs

```python
client.messages.create(
    model="claude-opus-5-6",
    max_tokens=32000,
    output_config={"effort": "high"},
    messages=[...],
)
```

- Set effort explicitly. Defaults differ between models, so an omitted value changes meaning when the model changes.
- Thinking counts toward `max_tokens`. Leave room: 64,000 is a safe ceiling at `xhigh`/`max`, 128,000 for agentic coding. Stream long responses. A response that stops with `stop_reason: "max_tokens"` needs a larger limit, not a different model.
- Changing top-level effort mid-conversation can invalidate the prompt cache. Hold it constant, or use per-message effort on models that support it.
- Thinking is always on for Fable, Opus and Sonnet in the current lineup. Don't send `thinking: {"type": "disabled"}` to them; it returns an error.

## Managed Agents

- Set `effort` on the agent's model object, or in a session's model override. The default can differ from the Messages API default for the same model, so set it explicitly.
- Orchestrator and subagents can each have their own model.

## Sources

- Claude Code model configuration: https://code.claude.com/docs/en/model-config
- Claude Code subagents: https://code.claude.com/docs/en/sub-agents
- Claude Code fast mode: https://code.claude.com/docs/en/fast-mode
- Effort (API): https://platform.claude.com/docs/en/build-with-claude/effort
