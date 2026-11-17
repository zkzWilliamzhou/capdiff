---
name: brainstorming
description: Design-first workflow. You MUST use this before any creative work, creating features, building components, adding functionality, or modifying behavior. Explores user intent, requirements and design before implementation. Hard gate: no code, scaffolding or implementation action until the design is presented and explicitly approved.
---

# Brainstorming

Local reconstruction of `obra/superpowers` brainstorming. Not a verbatim copy.
Upstream: https://github.com/obra/superpowers (MIT). Public audits flag the
plugin as HIGH risk because it hooks into the session to enforce its gate;
review before enabling in unattended pipelines.

## The rule

Do NOT invoke any implementation skill, write any code, scaffold any project,
or take any implementation action until you have stated what you intend and the
human partner has approved it. Ceremony scales with the task; the gate does not.

## Procedure

1. Read the project context first. Answering against a stale mental model
   reintroduces ambiguity.
2. Ask one question at a time. Refine intent, requirements, edge cases and
   success criteria.
3. Diverge narrowly: two or three approaches on the architectural path,
   recommendation first.
4. Write the design to disk. Include rejected alternatives and the limits.
5. Present it and stop. Wait for explicit approval.
6. Only then hand off to implementation planning.

## Red-flag rationalizations

These are the excuses the gate exists to stop:

- "This is too simple to need approval."
- "I already know what they want."
- "It is just a flag / a one-line change."
- "I will write the spec after the code."
- "Asking will slow things down."

## Not for

Mechanical changes with no design space: renames, formatting, dependency
version bumps. Using the gate there makes work slower without adding value.

## Applied in this repository

`docs/DECISION_LOG.md` is the design artifact: focal question, independent
ideation, criteria defined before scoring, adversarial review, evidence check,
rejected alternatives, and the decision. Implementation began only after the
narrow surviving wording was fixed.
