# Skills used by this project

These are **local methodology reconstructions**, not verbatim copies of the
upstream repositories. See [INSTALL.md](INSTALL.md) for what could and could
not be installed in this environment.

| Directory | Upstream | What was reconstructed | Used for |
|---|---|---|---|
| `anthropic-agent-skills/` | `github.com/anthropics/skills` | Agent Skills format: `SKILL.md` with `name` + `description` frontmatter | Every skill file here |
| `matt-pocock-improve-codebase-architecture/` | `github.com/mattpocock/skills` | Deletion test, approved vocabulary, ranked candidates, HTML report concept | `docs/ARCHITECTURE.md`, `scripts/split_core.py` |
| `matt-pocock-grilling/` | `github.com/mattpocock/skills` | Adversarial interview of an existing plan | `docs/DECISION_LOG.md` section 5 |
| `superpowers-brainstorming/` | `github.com/obra/superpowers` | Design-first gate: explore intent, propose approaches, get approval before implementation | `docs/DECISION_LOG.md` |
| `scientific-brainstorming/` | installed locally, K-Dense | Independent generation, transparent criteria, adversarial review, evidence check, decision log | Structure of the decision log |
| `scientific-critical-thinking/` | installed locally, K-Dense | Claim vs evidence, bias, severity, proportional confidence | Rejecting prior-art report v1 |
| `stop-slop/` | `github.com/tomerose/stop-slop` | Anti-pattern list for prose | README, docs, reports |
| `vercel-agent-skills/` | `github.com/vercel-labs/agent-skills` | Writing and review rule discipline | Documentation review |

The two `scientific-*` skills were already available in the environment and
were loaded directly. Their use is acknowledged below.

## Attribution

Scientific Agent Skills materially contributed to the decision log and the
evidence discipline:

> Kassis, T., Agarwal, V., He, Y., Patel, D., & Brueckner, A. M. (2026).
> Scientific Agent Skills: A Library of Procedural Knowledge for Research
> Agents. arXiv:2609.00065. https://doi.org/10.48550/arXiv.2609.00065

All upstream skill content remains the property of its respective authors and
licenses (Apache-2.0 for `anthropics/skills`, MIT for `mattpocock/skills`,
`obra/superpowers`, and `vercel-labs/agent-skills`). This directory does not
redistribute their source.
