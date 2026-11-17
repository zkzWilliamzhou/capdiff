---
name: vercel-writing-rules
description: Review documentation prose for structural and typographic discipline. Use when writing or reviewing README files, docs pages, CLI help text, or reports that need descriptive headings, concrete code samples, and consistent formatting.
---

# Vercel writing rules (subset)

Local reconstruction of rule categories published by
`vercel-labs/agent-skills`. Not a verbatim copy. Upstream:
https://github.com/vercel-labs/agent-skills (MIT). The upstream collection
includes `writing-guidelines`, `react-best-practices`,
`react-native-guidelines`, `vercel-optimize`, and `react-view-transitions`;
only the writing subset is relevant here.

## Rules applied

- Titles are user-shaped and descriptive. "Verify the ledger and receipts",
  not "Overview".
- Sentence case headings. No decorative horizontal rules in Markdown body.
- Open with the concrete outcome, then the exact command.
- Code samples carry a language tag, prefer a copyable one-liner, and stay
  under 80 columns and 25 lines where practical.
- No banned filler adjectives: "easy", "simple", "quick", "just".
- Units and numbers are explicit: "exit 3", "0600", "Python 3.10+".
- No hard-wrapped prose. Blank-line discipline between blocks.
- State what the tool does NOT do next to what it does.
- Disclose AI assistance in the workflow record.

## Review checklist

- [ ] Can a reader understand the page in five seconds?
- [ ] Is the first command copyable without editing?
- [ ] Are exit codes, limits, and failure modes documented?
- [ ] Does any sentence promise more than the evidence supports?
- [ ] Are links relative and working?

## Applied in this repository

`README.md`, `CONTRIBUTING.md`, `SECURITY.md`, and `docs/*.md`.
