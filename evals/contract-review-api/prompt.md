---
tags: [model-picker]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Bash]
---

We're building a contract review feature. Each request sends a 60-page vendor contract through the API and we need a list of risky clauses with reasoning. Legal will act on the output without re-reading the whole contract. Around 300 contracts a month. What model and effort should we run?
