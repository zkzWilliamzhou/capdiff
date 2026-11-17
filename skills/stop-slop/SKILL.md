---
name: stop-slop
description: Detect and remove AI-writing anti-patterns from prose. Use when writing or reviewing README files, documentation, release notes, reports, or any user-facing text that should read like a person wrote it.
---

# Stop slop

Local reconstruction of `tomerose/stop-slop`. Not a verbatim copy. Upstream:
https://github.com/tomerose/stop-slop (MIT). The upstream project describes 41
anti-patterns and a five-dimension score; this file records the rules actually
applied here.

## Delete on sight

- Throat-clearing openers: "Here's the thing:", "Let me be clear", "The truth
  is", "In today's fast-paced world".
- Binary contrasts: "Not because X. Because Y." Say Y.
- Business jargon: "navigate challenges", "deep dive", "game-changer",
  "unlock", "leverage synergies". Say "handle problems", "examine", "important".
- Adverb piles: "really", "just", "literally", "genuinely", "honestly",
  "simply", "basically".
- Fake agency: "the decision emerges", "the data tells us". Name who decided
  and who read the data.
- Vague significance: "The implications are significant". Say the specific
  effect, with a number where one exists.
- Hedged non-claims: "It is worth noting that", "It should be mentioned".

## Replace with

- A concrete subject and a concrete verb.
- A number, a command, or a file name.
- The limitation stated plainly.
- Short sentences. One idea per sentence.

## Five-dimension check

1. Opener: does the first sentence carry information?
2. Specificity: are there numbers, commands, paths, or dates?
3. Agency: is it clear who did what?
4. Compression: can any sentence be deleted without losing a fact?
5. Honesty: does any claim exceed its evidence?

## Applied in this repository

README, `SECURITY.md`, `docs/*.md` and CLI messages avoid the patterns above.
The security boundary is stated as a fact, not wrapped in significance claims.
