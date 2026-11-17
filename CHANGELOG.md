# Changelog

## 0.1.0

First working release. Not published to PyPI.

- Runtime capability receipts from CPython audit events: file reads/writes,
  filesystem operations, DNS and connect destinations, subprocess execution,
  imports, and native-code detection.
- Deterministic canonical JSON, SHA-256 capability digest bound to schema and
  normalizer versions.
- Diff with severity classification, text/HTML/SVG output, and shareable badge.
- Hash-chained approval ledger with `flock`-serialized appends, a sealed head
  anchor, receipt self-digest validation, and `verify`.
- Explicit human approval bound to one exact capability set; invalidation on
  any capability, schema, normalizer, or native-policy change.
- In-process enforcement of an approved baseline, with distinct exit codes for
  denial, escalation, ledger failure and confidence refusal.
- Private environment-name sidecar; environment values and raw argv never
  stored in public artifacts.
- Architecture pass: `core.py` split into `_base`, `normalization`, `model`,
  `ledger` and `render`, with a zero-logic compatibility facade. Behavior
  preserved byte-for-byte against `tests/golden/`.
- 76 tests: unit, end-to-end CLI, security, randomized fuzz, characterization
  and architecture.
- Explicit warning when the underlying filesystem ignores `chmod` and leaves
  `.capdiff/` state files accessible to other users.

### Known limits

- Not a sandbox. Native code and non-Python children are outside the
  observation boundary. See `SECURITY.md`.
- CPython 3.10+ only; audit-event coverage is version dependent.
- Concurrent writers are serialized on POSIX only.
- A single observed run is a sample, not coverage of all reachable behavior.
- The ledger is tamper-evident, not tamper-proof, against a same-user process.

### Migration notes

Any future change to `capability_digest`, token normalization, or
`EVENT_CLASSES` must bump `NORMALIZER_VERSION` and re-freeze the golden
artifacts exactly once, with an entry here. Old approvals are intentionally
invalidated by that bump.
