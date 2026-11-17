---
name: grilling
description: Attack an existing plan until it holds up. Use after brainstorming and before implementation, when a design or research conclusion needs to survive hostile questions about evidence, novelty, feasibility and hidden assumptions.
---

# Grilling

Local reconstruction of the `/grill-me` idea from `mattpocock/skills`. Not a
verbatim copy. Upstream: https://github.com/mattpocock/skills (MIT).

## Order

Brainstorm first, grill second. Brainstorming shapes a vague idea into a
design; grilling attacks a design that already exists.

## Procedure

1. Read the plan. Restate its claim in one sentence, without softening it.
2. Ask one hostile question at a time. Wait for an answer before the next.
3. Cover, in order:
   - What observation would make this claim wrong or uninformative?
   - Which alternative explanation fits the same result?
   - Which hidden dependency, confounder, or selection effect dominates?
   - Is authority, anchoring, or an attractive technology driving preference?
   - Could this cause harm, expose sensitive data, or enable misuse?
   - What is the smallest thing the author skipped?
4. Record the response, the mitigation, the residual uncertainty, and whether
   the plan was revised. Never record only pass/fail.
5. End with a verdict and the narrowest wording that survives.

## Rules

- Do not originate a replacement plan while grilling.
- Preserve minority views and dissent. Consensus is not truth.
- Distinguish located evidence from inference. A bounded search is not proof of
  worldwide novelty.
- Reject security theater: a change that looks protective but cannot hold
  against the stated threat.

## Applied in this repository

See `docs/DECISION_LOG.md` section 5 and `docs/WORKFLOW.md`. The novelty
griller produced ten fatal objections; each one that survived changed the
design.
