# Install status

**The upstream repositories could not be cloned into this environment.** A
network probe to `https://github.com/anthropics/skills.git` returned HTTP 403
from the sandbox. Some raw README content was readable through the web
fetcher, but no `git clone` or `npx skills add` was possible. Nothing here is
presented as an installed upstream skill.

What actually happened:

| Requested source | Verified from public descriptions | Locally reconstructed | Installed upstream |
|---|---|---|---|
| `anthropic/skills` | Yes, README via raw fetch | Yes | **No** |
| `mattpocock/skills` | Yes, including `improve-codebase-architecture` methodology | Yes | **No** |
| `vercel-labs/agent-skills` | Yes, skill list and rule categories | Yes | **No** |
| `tomerose/stop-slop` | Yes, 41 anti-patterns and 5-dimension scoring | Yes | **No** |
| `obra/superpowers` (brainstorming) | Yes, design-first hard gate | Yes | **No** |
| `scientific-brainstorming`, `scientific-critical-thinking` | Already present locally | Loaded directly | **Yes, pre-existing** |
| `improve-codebase-architecture` skill lookup | Method reconstructed from published description | Yes | **No** |

## Exact upstream install commands (for a machine with GitHub access)

```console
# Anthropic Agent Skills (Apache-2.0)
git clone https://github.com/anthropics/skills.git ~/.claude/skills/anthropic-skills
# Claude Code alternative:
#   /plugin marketplace add anthropics/skills
#   /plugin install example-skills@anthropic-agent-skills

# Matt Pocock skills (MIT): grilling, TDD, improve-codebase-architecture, ...
npx skills@latest add mattpocock/skills -a .
# Claude Code plugin alternative:
#   claude plugin install mattpocock-skills@claude-plugins-official

# Vercel Labs agent skills (MIT)
npx skills@latest add vercel-labs/agent-skills -a .

# obra Superpowers: brainstorming, writing-plans, TDD, systematic-debugging
npx skills add https://github.com/obra/superpowers --skill brainstorming
npx skills add https://github.com/obra/superpowers --skill writing-plans

# stop-slop (MIT)
git clone https://github.com/tomerose/stop-slop.git ~/.claude/skills/stop-slop
```

Note: public audits flag Superpowers as HIGH risk because it hooks into the
session to enforce its design gate. Review it before enabling in an unattended
pipeline. Third-party skills run with your permissions: read the source before
installing and prefer pinned versions.

## What was applied from each method

- **Brainstorming / deep thinking:** independent ideation before exposure to
  search results, one focal question, explicit in/out of scope, transparent
  criteria defined before scoring, adversarial review by a non-originating
  reviewer, evidence check that reopens ideation, and a decision log with
  dissent and revisit triggers. See `docs/DECISION_LOG.md`.
- **Grilling:** a hostile reviewer instructed to kill the chosen idea, with
  fatal objections and narrow surviving wording. See section 5 of the decision
  log and `ARCHITECTURE_REVIEW.md`.
- **improve-codebase-architecture:** the deletion test, the vocabulary
  (module, interface, depth, seam, adapter, leverage, locality), ranked
  candidates with strength badges, before/after sketches, and a facade that
  preserves behavior. See `docs/ARCHITECTURE.md`.
- **stop-slop:** no throat-clearing openers, no "not X, because Y" binary
  contrasts, no adverb piles, no vague significance claims, no business
  jargon. Applied to README and all docs.
- **Vercel writing rules:** descriptive headings, concrete commands, code
  samples with language tags, no hard-wrapped prose, no decorative rules in
  Markdown body.

## Verification of the reconstruction

The reconstruction is evidenced by the artifacts, not by the file names:
`docs/ARCHITECTURE.md` contains the deletion-test table and the approved
vocabulary; `docs/DECISION_LOG.md` contains criteria defined before scoring;
`docs/REVIEW_LOG.md` shows rejected work sent back for rework; and
`tests/test_characterization.py` proves the architecture pass changed no
behavior.
