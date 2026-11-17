# Review log: 10 rounds

Every round ends with a command actually run and its result. Work that could
not be reproduced was sent back. No completion claim here rests on an unrun
command.

Final state: **76 tests, 0 failures**; 11 frozen characterization artifacts
byte-identical; 12 concurrent writer processes with no lost records.

---

## Round 1 — First end-to-end smoke

**Examined:** `record`, `diff`, `gate`, `show`, `verify` on the demo targets.

**Found (5 real defects):**

| # | Defect | Fix |
|---|---|---|
| 1 | `cmd_*` handlers took `(args)` but were called with `(args, target)`, so `show`/`diff`/`gate`/`verify` raised `TypeError` | Dispatch puts `target` on the namespace; handlers read `args.target` |
| 2 | The runner treated the literal `python3` token as the script to `runpy`, producing `FileNotFoundError` for every target | Runner strips a leading interpreter token before `run_path` |
| 3 | A receipt contained 75 `env:exposed:NAME` capabilities, leaking the host environment inventory into a shareable artifact | Names replaced by one opaque `env:exposure:<hash>` token; exact names moved to a private `0600` sidecar |
| 4 | `render_html_diff` raised `ValueError: unsupported format character '}'` because of a literal `%` in CSS | Escaped as `100%%` |
| 5 | `atomic_write` chmod'ed the parent of a user-supplied report path to `0700` | `secure_parent` became an explicit opt-in; all shareable artifacts pass `False` |

**Verified:** `python3 -m capdiff record/diff/gate/show/verify` returned 0/3/3/0/0 as specified.

---

## Round 2 — Unit, end-to-end, security and fuzz suite construction

**Examined:** 58 newly written tests.

**Found (5 failures):**

| # | Failure | Root cause | Fix |
|---|---|---|---|
| 1 | `gate` returned exit 2 instead of 3 | Tests omitted `--baseline`; default `baseline` did not exist | Tests pass the label explicitly; later all label-taking commands gained validation |
| 2 | `import ctypes` did not set the native flag | `ctypes` is in `STDLIB`, so the noise filter discarded it before native detection | Native-module check moved before the stdlib filter |
| 3 | A random path injected `\n` into a capability token | Untrusted strings were interpolated raw | Lossless control-character escaping (`~XXXX`) plus a length-bounded token |
| 4 | Env-count assertion off by one | Sandbox env differs from the test process | Assert a positive count and the digest shape instead |
| 5 | String-form argv injected control characters into `proc:exec` | `argv.split()` bypassed `_safe_name` | Route through `_safe_name` |

**Verified:** `python3 -m unittest discover -s tests` → 58 tests, OK.

---

## Round 3 — Independent adversarial code review

**Examined:** all three source modules and all six test files by a hostile
reviewer. 27 findings were produced across concurrency, TOCTOU, ledger
integrity, CLI parsing, environment handling, hook safety and rendering.

**Manager action: partially rejected.** Five claims looked wrong. A verifier
was ordered to re-test each one by running Python rather than reasoning about
it.

---

## Round 4 — Claim verification (grilling the reviewer)

**Verified by execution:**

| Claim | Verdict | Evidence |
|---|---|---|
| `atomic_write` does not fsync before `os.replace` | **REJECTED** | `os.fsync(handle.fileno())` is inside the `with os.fdopen(...)` block, before the rename |
| `os.replace` onto a symlink clobbers the symlink target | **REJECTED** | Linux experiment: target content unchanged; the symlink entry itself was replaced by a regular file |
| The enforcement policy file is dead code | **REJECTED** | `runner_invocation` passes `--policy`; `_runner.main` opens it and uses `capabilities` and `env_names` |
| `render_html_diff` emits empty `<ul></ul>` | **REJECTED** | Format argument is `("<ul>%s</ul>" % notes) if notes else ""` |
| `read_ledger` can see a half-written temp file | **REJECTED** | Reader opens the final path; POSIX rename is atomic; temp path is never opened |
| `os.fspath` on an untrusted object re-enters the audit hook | **CONFIRMED** | `__fspath__` side effect fired and hook depth grew before a safety bailout |

**Fix from the one confirmed finding:** `normalize_path` now uses strict type
checks (`str`, `bytes`, stdlib `pathlib.Path`) and never calls `__fspath__` on
an untrusted object. The broad `except Exception` path now returns a
preallocated opaque token instead of allocating under pressure.

**Verified:** `test_untrusted_dunders_are_never_invoked_by_the_normalizer`
passes; 4000-event fuzz case passes.

---

## Round 5 — Architecture review (`improve-codebase-architecture`)

**Examined:** `core.py` (875 lines), `_runner.py`, `cli.py`, the golden suite.

**Method:** deletion test on every candidate; approved vocabulary (module,
interface, depth, seam, adapter, leverage, locality); six ranked candidates
with strength badges; a facade plan that preserves every public signature.

**Found (6 friction points),** including the full-ledger rewrite without a lock,
environment mutation inside the runner, duplicated hook/policy logic, and two
parallel path-literal implementations.

**Decision:** apply candidates 1, 2, 3, 4 and 6; reject the `workflow.py`
split as moving complexity without adding depth. Full report kept at
`../ARCHITECTURE_REVIEW.md`.

---

## Round 6 — Concurrency and ledger integrity

**Examined:** `append_ledger` under concurrent writers; chain truncation;
approval version drift.

**Found:** two simultaneous `record` processes each read the same tail and one
atomic replacement silently deleted the other's entry; a truncated tail still
validated cleanly; `find_approval` did not reject stale schema versions.

**Fix:** POSIX `flock` on a separate lock file, append-only single-line writes
under the lock, a sealed `ledger.head` anchor, `verify_head`, and
schema/normalizer checks on both `find_approval` and `approval_is_valid`.
`cmd_verify` now checks the anchor, all receipt self-digests, and refuses an
empty ledger unless `--allow-empty`.

**Verified:** 40-thread append test → 40 contiguous records with no loss;
truncation test → `LedgerError` on head mismatch.

---

## Round 7 — CLI hardening

**Found and fixed:**

- `record` silently overwrote a sealed receipt and appended a second ledger
  entry. Now refuses unless `--force`, which writes an explicit `supersedes`
  record.
- Raw target argv went into the ledger. Now only a SHA-256 digest is stored.
- `run --allow-native` could override an approved `allow_native=false` policy
  and suppress the confidence check. Now the approved receipt is the single
  source of truth and a conflicting flag exits 6.
- `--allow-unapproved` was a silent self-bypass. Now also requires
  `CAPDIFF_ALLOW_UNAPPROVED=1` and writes an `enforcement_unapproved` record.
- A runner that produced no receipt returned generic exit 1 with no audit
  trail. Now exits 5 and writes `enforcement_failed`.
- Label validation was missing on `show`, `diff`, `gate`, `approve`. Added
  everywhere, plus `safe_root` refusing a symlinked `.capdiff/`.
- `--yes` was indistinguishable from human review. Now records
  `actor_claimed: true`, `non_interactive: true`, and prints a loud warning.

**Verified:** 7 new CLI regression tests pass.

---

## Round 8 — Privacy, rendering and false assurance

**Found and fixed:**

- Env names in public receipts → opaque digest plus private sidecar.
- `secure_parent=True` applied to user paths → explicit opt-out.
- A swallowed `PermissionError` in the target hid a denial → runner reports
  `observer.denied` regardless of the target's exception handling; exit 4.
- Two identical low-confidence receipts produced a green "clean" badge →
  badge now says "low confidence".
- Control characters in tokens could inject lines into text/HTML/ledger →
  lossless escaping and HTML escaping of every interpolated value.
- `--out`/`--html`/`--badge` were written `0644` into arbitrary directories;
  `secure_parent=False` ensures no chmod of a directory capdiff does not own.

**Verified:** privacy, HTML-escaping, swallowed-denial and low-confidence-badge
tests pass; 4000-event fuzz case produces only single-line tokens.

---

## Round 9 — Architecture pass with zero behavior change

**Method:** `scripts/freeze_golden.py` froze 11 artifacts against the v1
monolith; `scripts/split_core.py` copied every function body verbatim by
slicing on exact markers; `core.py` became a zero-logic facade; the original
monolith was preserved at `docs/reference/core_v1_monolith.py.txt`.

**Verified:**

```
python3 -m unittest discover -s tests
Ran 68 tests ... OK          (before the split)
Ran 74 tests ... OK          (after the split, 6 architecture tests added)
```

`tests/test_characterization.py` was not edited and still compares all 11
artifacts byte-for-byte. `test_facade_reexports_are_identical_objects` asserts
18 legacy names are the same objects. `test_facade_contains_no_function_definitions`
parses the facade AST and finds zero `def` nodes.

---

## Round 10 — Final audit

**A. Full suite:** `python3 -m unittest discover -s tests` → **76 tests, OK**.

**B. Clean demo from scratch:** `sh examples/demo/run_demo.sh` →
`diff=3`, `gate=3`, benign enforced run `=0`, credential-read attack `=4`,
`verify=0` with `anchor ok, 5 records`. All exit codes match the documented
table.

**C. Multi-process ledger stress:** 12 independent Python processes appending
concurrently → 0 failures, 12 records, contiguous `seq`, all payloads present,
`anchor ok, 12 records`.

**D. Static scan:** an initial broad AST scan flagged 11 candidates. Every one
was reviewed and dismissed as benign (`re.compile` with literal patterns,
`json.load`/`json.loads` on capdiff-owned data, the required `subprocess`
import). A refined scan found **0** bare `eval`/`exec`/`__import__`, **0**
`pickle`/`yaml`/`marshal` loads, and **0** `shell=True`.

**E. Metadata, links, permissions:** `pyproject.toml` declares `capdiff 0.1.0`,
`>=3.10`, and the console script. All relative Markdown links resolve. All 11
required documents exist.

**F. New finding:** all 10 `.capdiff/` state files were `0777` even though the
code chmods them to `0600`. A probe showed `/data/workspace` silently ignores
`chmod` while `/tmp` honors it. This is a filesystem artifact, not a code bug,
but claiming privacy would be dishonest. Fixed by adding
`insecure_state_files()` and a warning on `record`, `run` and `verify`, plus
`os.fchmod` on the lock file. Documented in `SECURITY.md`.

**Verified after the fix:** `python3 -m unittest discover -s tests` → **76
tests, OK**; `tests.test_characterization` → 3 tests, OK;
`python3 -m compileall -q capdiff scripts tests` → OK; demo still returns the
expected exit codes.

---

## Summary of rejected work

| Work | Why rejected | Outcome |
|---|---|---|
| Prior-art report v1 | Unverified repos and star counts used as evidence in comparison tables | Reworked with exact URLs, quotes and an excluded-unverified section |
| Code-review report (5 of 6 disputed claims) | Factually wrong on fsync, symlink replace, dead code, empty `<ul>`, temp-file visibility | Rejected; only the confirmed `os.fspath` finding acted on |
| First product idea (review debt) | Near substitutes found after an evidence check | Killed, replaced by the capability-receipt design |
| Docs-verifier idea | Zero-config semantic prose checking needs an LLM judge | Dropped as failing a binary gate |
| `workflow.py` CLI split | Deletion test: complexity would merely move | Rejected as packaging without depth |
| Broad static-scan findings | All false positives | Reviewed line by line, dismissed with reasons |
