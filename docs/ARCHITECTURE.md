# Architecture: the deepening pass

This document records the `improve-codebase-architecture` pass applied to the
v1 monolith. Method: surface architectural friction, apply the deletion test,
and propose refactors that turn shallow modules into deep ones, aiming at
testability and AI-navigability.

Hard constraint from the task: **change zero observable behavior**. The
characterization suite in `tests/golden/` was frozen against the v1 monolith by
`scripts/freeze_golden.py`, and `tests/test_characterization.py` compares every
pure output byte-for-byte. `scripts/split_core.py` copies each function body
verbatim out of the monolith by slicing on exact markers, so no implementation
was retyped.

## Vocabulary

module, interface, depth, seam, adapter, leverage, locality. A deep module hides
complexity behind a small interface. A seam is where two policies can change
independently. An adapter keeps process or filesystem effects at a named edge.
Leverage is how much behavior one interface controls. Locality is how close
related reasons-to-change sit to each other.

## Deletion test on the v1 monolith

The deletion test: if a suspected module vanished, would deleting it concentrate
complexity in one place, or merely move it?

| Candidate | Result | Interpretation |
|---|---|---|
| `normalization` | Deleting it would **concentrate** complexity | Event dispatch, path tokens, timing classification, opaque fallback and native detection collapse into one undifferentiated whole. Real seam |
| `ledger` | Deleting it would **concentrate** complexity | Append invariants, chain verification, atomic replacement, approval validity and actor claims scatter across CLI and receipt code. Real seam |
| `model` | Deleting it would **concentrate** complexity | Digest semantics, severity, receipt shape and diff rules are one domain. Real seam |
| `render` | Deleting it would **weakly concentrate** complexity | Pure output contracts. Shallow by design, but worth isolating because its bytes are frozen |
| `_runner` | Deleting it would **concentrate** complexity | Process bootstrap, hook lifecycle, env policy and exit semantics belong at one adapter edge. It is a necessary seam, not a shallow file |
| `cli` | Deleting it would **mostly move** complexity | Thin command router. Splitting it into `commands/` would add structure without depth. Kept, but narrowed to orchestration |
| `core` as facade | Deleting it would **concentrate** complexity | One import surface prevents transitive breakage and holds the legacy names |

The v1 `core.py` was 875 lines mixing eight responsibilities. It was not split
because it was "too big": it was split because the audit hook (a
performance- and safety-sensitive seam) was importing `tempfile`, `platform`
and HTML templates. That is a locality defect, not a size defect.

## Ranked candidates

### 1. Pure `capdiff.normalization` seam — Strong

**Files:** `capdiff/normalization.py`, `capdiff/core.py`, `capdiff/_runner.py`
(no change needed).

**Problem:** the hook called a function that lived in a module also owning file
I/O and rendering. A caller could not test path normalization without importing
ledger code.

**Solution:** one interface, `normalize_event(event, args, ctx)`, over an
explicit context of `root`, `home`, `ignore`. The module imports `_base` only.
No `json`, `tempfile`, `time`, `platform`, `subprocess` or filesystem writes.
Every untrusted argument is handled by type checks; `__fspath__` is never
invoked.

**Benefits:** the hook's safety constraints are now enforceable by an import
test (`test_hook_module_has_no_persistence_or_rendering_imports`). Locality
improves: token rules and event rules sit together. Leverage is high because
one function controls every receipt's contents.

**Deletion test:** concentrates. **Applied.**

### 2. `capdiff.ledger` with an append/read interface — Strong

**Problem:** `append_ledger` re-read and re-serialized the entire chain on every
call (O(n²) over a session) and had no lock, so two concurrent `capdiff record`
processes silently lost one another's entries.

**Solution:** all filesystem effects moved behind one module. Writers are
serialized with `flock` on POSIX; the chain is appended one canonical line at a
time; a sealed `ledger.head` anchor is written after each append so truncation
is detectable. Receipt self-digest validation and approval validity share the
module's digest policy.

**Benefits:** the invariant is testable without a child process. Concurrency is
covered by `test_concurrent_appends_do_not_lose_records`. This is a real defect
fix, not a packaging change.

**Deletion test:** concentrates. **Applied.**

### 3. `capdiff.model` — Strong

**Problem:** digest, severity, receipt construction and diff rules were
interleaved with persistence code.

**Solution:** pure domain module with no I/O. Receipts are values; the ledger
decides how to store them. `capability_digest` binds schema version, normalizer
version, capability set, native policy, symlink policy and DNS policy, so a
normalizer change invalidates old approvals.

**Deletion test:** concentrates. **Applied.**

### 4. `capdiff.render` — Worth exploring

Shallow by design. Isolated because every byte is frozen by `tests/golden/`.
No template engine, no dependency. **Applied.**

### 5. Narrow `cli` to orchestration — Worth exploring

`cli.py` still owns argparse, subprocess and terminal prompting, but it no
longer invents ledger payload shapes inline without guardrails: label
validation, root validation, refusal to overwrite sealed receipts, single-source
native policy, and distinct exit codes are all explicit. A `workflow.py` layer
was **rejected**: it would move complexity without adding depth, and it would
put a second dispatch surface between the CLI and the domain modules.

**Deletion test:** mostly moves. **Partially applied.**

### 6. Compatibility facade — Strong, prerequisite

`capdiff/core.py` now contains zero function definitions. Every legacy name is
re-exported with identical object identity, proven by
`test_facade_reexports_are_identical_objects`. `Path` is re-exported because
`cli.py` and `_runner.py` used `core.Path`. The v1 monolith is preserved at
`docs/reference/core_v1_monolith.py.txt` as evidence.

**Applied.**

## Interface map after the pass

```
capdiff/_base.py          constants, exceptions, canonical codec      (dependency root)
      |
      +--> capdiff/normalization.py   pure, hook-safe, no I/O
      +--> capdiff/model.py          pure domain values
      |         |
      |         +--> capdiff/ledger.py   all filesystem effects, flock, chain
      +--> capdiff/render.py         pure output contracts
      |
capdiff/core.py            facade (zero logic)
capdiff/_runner.py          process adapter: hook lifecycle, target execution
capdiff/cli.py              command router
```

Acyclic. `normalization` cannot import `ledger`, `model`, `render`, `cli`,
`subprocess` or `tempfile`; an AST test enforces this.

## Proof that behavior did not change

1. `scripts/freeze_golden.py` froze 11 artifacts against the v1 monolith:
   canonical JSON, two digests, a severity table, diff JSON/text/HTML, two SVG
   badges, a path table and an event-normalization table.
2. `scripts/split_core.py` copied bodies verbatim and preserved the monolith as
   a reference file.
3. `tests/test_characterization.py` recomputes all 11 artifacts and compares
   byte-for-byte. It passed before and after the split without being edited.
4. The full suite went from 68 passing tests to 76 passing tests (6 architecture
   tests and 2 ledger-hardening tests added), with no existing test modified to
   accommodate the refactor.
5. `tests/test_architecture.py` asserts the facade has no `def`, that every
   legacy name survives, that re-exports are identical objects, that the hook
   module has no persistence imports, and that the package has no third-party
   imports.

## Concrete friction fixed alongside the seams

- Full-ledger rewrite with no lock -> locked append + sealed head.
- `os.fspath()` called on untrusted objects inside the hook -> strict type checks.
- Broad `except Exception` allocating on the error path -> preallocated opaque token.
- Duplicate path-literal logic in `open` and filesystem branches -> left verbatim to protect frozen bytes; recorded as a known locality debt, not silently "cleaned up".
- `secure_parent=True` applied to user report paths -> explicit opt-out at every shareable-artifact call site.
- Env names written into public receipts -> opaque digest plus private sidecar.
- `--allow-native` on `run` overriding an approved policy -> single source of truth from the approved receipt.
