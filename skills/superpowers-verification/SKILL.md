---
name: verification-before-completion
description: Evidence-first completion gate. Use before claiming any work is done, before reporting a test as passing, and before declaring a bug fixed. Requires running the verification command and reading its actual output, not asserting a likely result.
---

# Verification before completion

Local reconstruction of the verification discipline in `obra/superpowers`.
Upstream: https://github.com/obra/superpowers (MIT).

## Rule

Never claim success without evidence from a command actually run in this
session. "Should pass", "looks correct", and "the fix is obvious" are not
evidence.

## Procedure

1. Name the exact claim you are about to make.
2. Name the command that would falsify it.
3. Run the command. Read the full output, including stderr and exit code.
4. Record the command, the exit code, and the relevant output lines.
5. If the command did not run, say the claim is unverified.
6. For a bug fix, also run the regression test that failed before the fix.

## Applied in this repository

`docs/REVIEW_LOG.md` records ten rounds, each with the verification command and
its result. Review reports that could not be reproduced were sent back; one
report lost five of six disputed claims to direct re-testing. No completion
claim in this repository rests on an unrun command.
