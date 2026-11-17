# Workflow and agent roles

The task asked for a workflow, specialized agents, and strict management. This
is the record of what actually ran, who owned what, and what the manager
rejected.

## Workflow

```
 0. Intake and scope
 1. Skill acquisition (with source verification)
 2. Independent ideation (no examples shown first)
 3. Prior-art research (two independent agents)
 4. Adversarial novelty grilling
 5. Pre-implementation threat model
 6. Decision log: criteria, scoring, dissent, gate
 7. Implementation (one module, frozen behavior)
 8. Characterization freeze
 9. Review rounds x N (find, fix, re-verify)
10. Architecture deepening (zero behavior change)
11. Final audit, docs, packaging
```

Steps 2, 3 and 5 were deliberately separated. Ideation came before the
literature check to reduce anchoring; the literature check reopened ideation and
killed the first idea. Evidence assessment never passed as validation.

## Agents

| Agent | Specialization | Deliverable | Manager verdict |
|---|---|---|---|
| Prior-Art Research A | Six-area landscape: attribution, rule linting, docs verification, information flow, undo/audit, capability receipts | Markdown report | **Rejected.** Named many repos with "unverified" stars and URLs, then used them in comparison tables. Sent back |
| Prior-Art Research A (rework) | Same two questions, evidence-only, exact URLs and quotes | Markdown report, `no direct equivalent located within this bounded search` | Accepted with a narrowed claim |
| Product / Distribution Research | What drives 100k+ stars, 2025-26 AI-coding pain points | Markdown report with ceilings and constraints | Accepted. Used to replace "105k stars" as an engineering KPI |
| Novelty Griller | Adversarial prior-art hunt against the chosen concept, 5 fatal-objection classes | `SURVIVES` verdict with narrow wording | Accepted. Forced the "not a sandbox" boundary into every artifact |
| Security Threat-Model | STRIDE, 10 named bypasses, confidence schema, README wording, ranked tests | Threat model | Accepted. Section 4 wording copied into `SECURITY.md` |
| Architecture Review | `improve-codebase-architecture` deletion test, ranked candidates, facade plan | `../ARCHITECTURE_REVIEW.md` | Accepted. Drove `scripts/split_core.py` |
| Independent Code Review | 27 findings across concurrency, TOCTOU, ledger, CLI, env, hook, rendering | Red-team report | **Partially rejected.** Five claims were wrong; sent back for verification |
| Claim Verifier | Re-tested six disputed claims by running Python | 5 REJECTED, 1 CONFIRMED | Accepted. Only the confirmed `os.fspath` finding was acted on |
| Implementation | Code, tests, fixes | `capdiff/` package | Accepted after 10 review rounds |
| Manager (this role) | Scope, gate, reject low-quality work, demand rework, verify | Final zip | n/a |

## Strictness log

Rejections were not cosmetic:

- Prior-art report v1 was rejected because it presented unverified
  repositories as established evidence. The rework was forbidden to conclude
  anything from a name it could not source, and had to separate unverified names
  into an excluded section.
- Code-review v1 was rejected in part because five specific claims were
  factually wrong: fsync ordering, `os.replace` onto a symlink, a "dead code"
  policy file, empty `<ul></ul>` output, and reader visibility of a temp file.
  A verifier re-ran each claim. Four were disproved by quoting source or by a
  POSIX experiment; the fifth (`os.fspath`) was confirmed and fixed.
- The first product idea (AI-code review debt / line-level human attestation)
  was dropped after prior art and a bounded re-check showed near substitutes and
  a weak novelty claim. That was a real kill, not a re-label.
- A second candidate (universal documentation verifier) was dropped because
  zero-config semantic checking of prose requires an LLM judge, which breaks
  the no-API-key constraint.

## Rules each agent had to follow

- Label claims as idea, assumption, prediction, located evidence, or decision.
- Never state a star count or a repository fact without a retrieved source.
- Distinguish research prototypes, platform features, and installable OSS.
- State search boundaries; never claim absolute worldwide novelty.
- The security agent had to state which bypasses are unfixable at this layer
  instead of proposing theater.
- The architecture agent had to apply the deletion test to every candidate and
  use the approved vocabulary exactly.
- Every code change had to leave `tests/golden/` byte-identical or be rejected.

## Skills

The requested upstream skill collections could not be cloned from GitHub in
this environment (`git ls-remote` returned 403). Their methods were
reconstructed locally from verifiable public descriptions and are recorded in
[`skills/`](../skills/README.md) with exact upstream URLs and install commands.
`skills/INSTALL.md` states plainly what was and was not installed. The methods
actually used here were: structured independent ideation, adversarial grilling,
evidence-first critical review, the deletion-test architecture pass, and
anti-slop writing rules.
