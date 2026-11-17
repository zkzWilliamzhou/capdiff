---
name: improve-codebase-architecture
description: Surface architectural friction and propose deepening opportunities, refactors that turn shallow modules into deep ones, aiming at testability and AI-navigability. Use when a codebase has grown hard to navigate or test and you need ranked refactor candidates before committing to a redesign. Exploration and design only, not an executor.
---

# Improve codebase architecture

Local reconstruction of the method published by `mattpocock/skills`. Not a
verbatim copy. Upstream: https://github.com/mattpocock/skills (MIT).

## Goal

Surface architectural friction and propose deepening opportunities: refactors
that turn shallow modules into deep ones. The aim is testability and
AI-navigability.

## Vocabulary

Use these terms exactly: **module, interface, depth, seam, adapter, leverage,
locality**. Do not drift into "component", "service", "API", or "boundary" when
describing the design.

## Deletion test

Apply it to anything suspected of being shallow:

> Would deleting it concentrate complexity, or just move it?

A "yes, concentrates" is the signal. A "just moves" result means the split is
packaging, not design.

## Process

1. **Explore.** Read the codebase and its recent change hot spots. Apply the
   deletion test to each candidate module. Record the result explicitly.
2. **Report.** Write a self-contained HTML file to the OS temp directory so
   nothing lands in the repo. Each candidate is a card with: files, problem,
   solution, benefits, a before/after diagram, and a strength badge of
   **Strong**, **Worth exploring**, or **Speculative**.
3. **Stop.** Do NOT propose interfaces yet. Ask the user which candidate to
   explore.
4. **Grill.** After selection, run the grilling loop and record decisions as
   they crystallize.

## Rules

- Refuse to propose solutions early.
- Rank by leverage and locality, not by line count.
- A shallow module can still be a necessary seam. Say so.
- Never apply this to greenfield code with no friction yet.
- When a zero-behavior-change constraint exists, freeze outputs first, copy
  function bodies verbatim, keep a compatibility facade, and prove identity
  with byte-for-byte tests.

## Applied in this repository

See `docs/ARCHITECTURE.md`: deletion-test table, six ranked candidates, the
facade, and proof that 11 frozen artifacts stayed byte-identical.
