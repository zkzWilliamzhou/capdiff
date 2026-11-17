# Brainstorming and decision log

Date: 2026-11-10/11. Decision owner: the manager. Every output below is a
proposal or a decision, never a finding.

## 1. Focal question

> What general-purpose, installable, zero-config developer tool could plausibly
> earn 105k+ GitHub stars, does something no verified existing tool does, and
> genuinely reduces a real 2025-26 pain?

Scope: installable CLI (not a list, course, model release, or platform-backed
agent). Constraints: stdlib-only Python 3.10+, no account, no API key, no root,
no daemon, no cloud, runs in under a minute on first contact. Out of scope:
clinical, financial, legal advice; anything requiring human subjects; anything
that claims to sandbox untrusted code.

## 2. Independent ideation (examples withheld)

Nine candidate directions were generated privately before any search result was
shown. Each was recorded with an ID, assumptions, a predicted observation, and a
possible disconfirming observation.

| ID | One-sentence statement | Predicted observation | Disconfirming observation |
|---|---|---|---|
| I01 | Attribute code lines to AI vs human and measure unreviewed "review debt" | Teams can see which generated lines nobody signed | Attribution tools already capture authorship; review attestation is a thin add-on |
| I02 | Compile `AGENTS.md`/`CLAUDE.md` rule files into a typed IR and validate claims against the repo | Stale commands and contradictions are caught in CI | Several linters already cover paths, duplicates, token bloat |
| I03 | Verify every claim in Markdown docs against the live repo | A README that lies about a flag fails CI | Prose-level verification needs an LLM judge; zero-config breaks |
| I04 | Standalone deterministic information-flow guard for LLM agent tool calls | Untrusted text cannot reach privileged arguments | CaMeL/FIDES/Progent exist as research or framework features |
| I05 | Transactional undo and audit of agent file changes | Every agent action is reversible | Many checkpoint/rewind tools exist |
| I06 | **Runtime capability receipt + diff + approval + enforcement** | Two runs produce a comparable set of touched files/env names/hosts/processes; a new one fails CI | AppArmor complain-mode plus `aa-logprof` is the same workflow pattern at kernel level |
| I07 | Prompt-injection payload scanner for repository content | Malicious README instructions are flagged | Detection is heuristic and evasion is trivial |
| I08 | "Context budget" linter for agent instruction sprawl | Token waste is quantified | Overlaps I02 |
| I09 | Certificate showing what an AI agent actually did in a session | Auditable handoff between agent and human | Overlaps I05/I06 |

Minority view preserved: I07 was argued for by a security-first perspective but
lost on the criterion "detectable effect rather than guessed intent".

## 3. Criteria defined BEFORE scoring

| Criterion | Direction | Weight |
|---|---|---|
| Verified gap against located prior art | higher is better | 0.25 |
| Time-to-first-result under 60 seconds | lower is better | 0.20 |
| Real pain with 2025-26 evidence | higher is better | 0.15 |
| Honest security boundary (no sandbox claim) | binary gate | gate |
| Zero-config / no API key / stdlib only | binary gate | gate |
| CI-integrable with distinct exit codes | higher is better | 0.15 |
| Shareable artifact (report/badge) | higher is better | 0.10 |
| Broad addressable audience | higher is better | 0.10 |
| Implementation feasibility in this session | higher is better | 0.05 |

Vetoes were not hidden inside an average. I03 failed the zero-config gate. I01
and I05 failed the verified-gap criterion after the evidence check. I04 failed
the feasibility criterion and had strong prior art.

## 4. Evidence check and reopened ideation

Two independent prior-art reports were commissioned. The first was rejected for
using unverified repositories as evidence. The rework was restricted to sources
it could retrieve, and concluded: `no direct equivalent located within this
bounded search` for both review-debt attestation and agent-session CI gating.

Independent web checks then located real near-substitutes: `ctxlint` for stale
context files, `git-cognitive` for cognitive debt with commit endorsements,
`git-ai` for line-level attribution, AppArmor complain mode plus `aa-logprof`,
VSBox (PEP 578 hooks plus OS sandboxes), CaMeL, FIDES, AgentDojo, `strace`,
ReproZip, and static capability detectors.

The idea was reopened after this check. I01 was **killed**: `git-cognitive`
already endorses AI-attributed commits and tracks zombies, and GitLab merge
approvals already provide a human gate, so "review debt" was too crowded. I06
survived only after being narrowed from "does not exist in the world" to "no
verified installable tool combining these five functions".

## 5. Adversarial grilling (self-grilling)

A hostile reviewer was told to kill I06. It found the strongest prior art and
ten fatal objections. Verdict: **SURVIVES**, under this exact wording:

> A Python-runtime capability monitor and change detector that runs a program
> under CPython audit events, normalizes observed file, environment-name,
> network-destination, subprocess, and non-stdlib import events; compares two
> normalized observations; and blocks unobserved events through Python audit
> exceptions for programs that remain within the monitored interpreter and
> auditable standard-library interfaces.

Objections that changed the design:

| Objection | Change forced |
|---|---|
| CPython docs say audit hooks are not suitable for sandboxing | Removed every sandbox claim; `BOUNDARY` text in every artifact |
| C extensions / `ctypes` bypass events | Native detection, `confidence: low`, approval denial |
| Audit events may fire after the operation | `pre`/`post` classification; only `pre` events denied |
| A first observed run is a permission slip, not a decision | Explicit human approval bound to exact digest before enforcement |
| Local ledger can be recreated with a new genesis | Renamed to tamper-*evident*; sealed head anchor; documented limit |
| `--yes` lets an agent self-approve | Recorded `actor_claimed` and `non_interactive`; loud warning |
| Env var names are themselves sensitive | Opaque digest in receipts; names only in private `0600` files |
| A clean diff on low-confidence inputs is false assurance | Badge shows "low confidence" |
| Path tokens with control characters inject report lines | Lossless escaping plus length bound |
| One run is a sample, not coverage | Documented in README and SECURITY |

## 6. Decision

**Selected: I06, implemented as `capdiff`.** Rationale: it passed both binary
gates, had the clearest verified gap, produces a visible result in one command,
and its hardest limitation can be stated honestly instead of hidden.

Rejected alternatives and why: I01 (crowded), I02 (overlapping linters), I03
(LLM dependency), I04 (research-stage prior art), I05 (mature checkpoint
tools), I07 (heuristic detection), I08 (subset of I02), I09 (subset of I06).

Unresolved risks: audit-event coverage is CPython-version dependent; a hostile
in-process target can bypass the hook; receipt portability across machines is
indicative only; a one-run baseline is incomplete; same-user tampering cannot
be prevented.

## 7. Star-target honesty

The 105k target was **not** converted into an engineering requirement. Public
November 2026 trackers put focused CLIs like `fzf` at ~84k and `ripgrep` at
~70k, while six-figure repos are mostly lists, curricula, model releases, or
platform-backed agents. Stars measure attention, not usage. The controllable
levers (first-run result, copy-paste install, shareable report, CI gate,
responsive docs) were built; the star count was left as an external visibility
hypothesis. No growth claim is made.

## 8. Revisit trigger

Reopen the decision if: CPython changes audit event coverage materially; a
verified installable direct equivalent appears; or a kernel-level zero-config
capability diff becomes available without root.
