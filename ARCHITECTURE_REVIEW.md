# capdiff Architecture Review — v1 Monolith

## Executive summary

The v1 codebase is not “a module that does too much” in the superficial sense. It is one deliberately frozen behavior surface whose public functions are directly asserted by `tests/golden/`. That makes the right goal not reorganization for its own sake, but *deepening*: replace accidental module boundaries with seams that separate pure behavior from filesystem and process effects while preserving every byte of the frozen contract. The strongest candidates are (1) a pure `normalization` module behind a one-call interface, (2) a `ledger` module with a swappable append and read interface, and (3) a dedicated `runtime` process adapter that removes environment mutation, policy loading, and artifact writing from the audit hook. `_runner.py` fails the deletion test: removing it would concentrate process bootstrap, audit-hook lifecycle, enforcement, and failure semantics. `cli.py` passes a narrower test only because it is genuinely shallow command routing, but it still embeds ledger and IO calls that should move behind a domain interface.

Every proposed change must preserve the exact signatures and outputs documented below; otherwise it is a behavior change, not a refactor. The frozen suite compares only pure outputs, not file permissions, ledger contents, exact timestamps, or full receipt JSON. Therefore, a compatibility facade plus `python -m pytest tests/golden/` is necessary but insufficient. Add a `preserve_goldens` property-based golden test, full receipt JSON fixtures, and a controlled filesystem test double before merging any candidate. No candidate requires new dependencies, and none should add process-level controls beyond the existing environment allowlist.

## Scope, method, and constraint interpretation

The review reads four real source files rather than inferring behavior from the supplied description: `capdiff/core.py`, `capdiff/_runner.py`, `capdiff/cli.py`, `tests/test_characterization.py`, `scripts/freeze_golden.py`, and the frozen artifacts in `tests/golden/`. The description accurately conveys the responsibilities, but it omits line-level defects and overstates the coverage of the suite. The suite locks nine artifacts and two transformation tables; it does not lock receipt construction, ledger serialization, the approval validity rule, path permissions, or runner exit semantics.

The mandated constraint is stricter than “no new public behavior”: byte-identical outputs must remain byte-identical. That means renderers may not change whitespace, attribute order, attribute values, `xmlns`, SVG arithmetic, HTML escaping, or the embedded version string `0.1.0`. Likewise, `normalize_event` must preserve its tuple output, ignored-event handling, exception swallowing, and opaque fallback tokens. This review treats the frozen bytes as the primary specification for those functions, with the source as the secondary specification for everything else.

“AI-navigability” is interpreted conservatively. A deep module should have a small interface, predictable locality, and obvious reasons to change. Splitting a 780-line module into five files named after nouns would make the system harder to navigate, not easier. Splits are proposed only where a distinct runtime policy, failure mode, or test boundary exists.

## Deletion-test results

The deletion test asks: if this module vanished, would its removal concentrate the system’s complexity in one place, or merely move it to another file? “Concentrates” means the candidate is a meaningful abstraction; “just moves” means it is packaging.

| Candidate module | Deletion-test result | Interpretation |
|---|---:|---|
| `capdiff.normalization` | **No, would concentrate** | Event dispatch, path normalization, timing classification, opaque fallback, native detection, and audit-time constraints become one undifferentiated whole. |
| `capdiff.ledger` | **No, would concentrate** | Append/read invariants, cryptographic verification, atomic rewriting, approval validity, and actor identity would remain mixed with capability analysis and CLI concerns. |
| `capdiff.runtime` | **No, would concentrate** | Audit-hook lifecycle, target execution, env allowlisting, policy loading, receipt persistence, boot confirmation, and exit semantics are currently entangled. |
| `capdiff.render` | **No, but weakly** | Text/HTML/SVG formatting and HTML escaping would otherwise remain mixed with domain logic; however, this is valuable only because it isolates frozen string behavior. |
| `capdiff.cli` | **Yes, mostly moves** | It is a shallow command router. Extracting it would create `commands/`, `formatters/`, and similar empty structure without increasing depth. Keep it, but reduce its direct `core` surface. |
| `capdiff.core` as a compatibility facade | **No, would concentrate** | After decomposition, retaining one import surface prevents transitive breakage and provides a single place to preserve legacy names and behaviors. |

The runner requires emphasis. Deleting `_runner.py` would push audit-hook installation back into `cli.py`, force `runpy` and `subprocess` semantics into the same module, and make boot confirmation harder to reason about. Its 242 lines combine at least four different policies. It is a shallow *file*, but a necessary *seam* between the outer CLI process and the observed target process.

## Frozen behavior contract: exact functions and outputs that must not change

The compatibility plan starts from the suite in `tests/test_characterization.py`, not from the current module layout. The following items must retain identity-compatible inputs and byte-identical outputs after refactoring:

1. `capdiff.core.canonical_json(obj)` must return the same UTF-8 JSON text, including key order, `separators=(",", ":")`, and `ensure_ascii=False`.
2. `capdiff.core.capability_digest(capabilities, allow_native=False, symlink_policy="lexical-only", dns_policy="separate", normalizer_version="1.0.0")` must return the same `"sha256:"` string for identical canonical payloads.
3. `capdiff.core.normalize_path(value, root, home)` must return the same token or `None` for every input in the `PATHS` table, including `""`, `3`, `b"/tmp/x"`, the Windows-shaped path, the NFC and NFD café paths, and `$ABS`/`$HOME`/`$ROOT` substitution.
4. `capdiff.core.normalize_event(event, args, ctx)` must return an equal `(caps, timing, native, note)` tuple for every `EVENT_CASES` input, including the unknown event, the `int` open argument, and the native `ctypes` import. The `ctx` keys must remain `root`, `home`, and `ignore`.
5. `capdiff.core.severity(cap)` must classify every capability in `ESCALATED` identically.
6. `capdiff.core.diff_receipts(old, new)` must produce the canonical diff JSON, with the same `added`, `by_severity`, `removed`, `max_severity`, `confidence`, `notes`, schema, labels, and digests.
7. `capdiff.core.render_text_diff(result)` must return the same multiline string, indentation, pluralization, and `BOUNDARY` text.
8. `capdiff.core.render_html_diff(result)` must return an identical HTML document, including the `0.1.0` version, CSS, element order, color codes, escaped labels, and `<meta>` content.
9. `capdiff.core.render_badge(result)` must return the same SVG, including namespace, dimensions, gradient, rectangle arithmetic, and text placement.
10. The frozen input files must continue to be read as UTF-8 text with newline handling identical to the suite.

Receipt construction is not fully frozen, so it needs a second contract. `build_receipt` must retain its current parameter order, default values, capability cap, timestamp format, hash construction, and full dictionary shape. `save_receipt`, `load_receipt`, `append_ledger`, `read_ledger`, `find_approval`, and `approval_is_valid` must keep their current signatures. The ledger record shape, sequence rule, genesis hash, required keys, `canonical_json` canonicalization, and atomic-replacement behavior must remain unchanged.

`BOUNDARY`, `SCHEMA_VERSION`, `NORMALIZER_VERSION`, `GENESIS`, `EVENT_BUDGET`, `MAX_CAPABILITIES`, `EXIT_*`, `EVENT_CLASSES`, `DEV_NULL_PATHS`, `SECRET_ENV_RE`, `CREDENTIAL_PATH_RE`, `NATIVE_SUFFIXES`, `NATIVE_MODULES`, and `STDLIB` must remain importable from `capdiff.core`. Their values must not change. This is a compatibility obligation, not an endorsement: global policy tables are useful now only because they are versioned and directly consumed by tests.

## Ranked refactor candidates

### 1. Extract a pure `capdiff.normalization` seam with an explicit context interface

**Files:** `capdiff/normalization.py` (new), `capdiff/core.py` (facade), and the eventual unit tests. No change to `_runner.py` or `cli.py`.

**Problem:** `core.py` mixes pure lexical transforms with receipt construction, hash chaining, file IO, and rendering. `normalize_event` is ~135 lines of event dispatch, yet `_runner.py` calls it from a performance- and safety-sensitive audit hook. A caller cannot test path normalization, timing classification, or native detection without accepting the monolith’s global constants, ignore-set construction, and renderer imports.

**Solution:** Create `capdiff.normalization` containing `NormalizationContext` or a frozen `Mapping`, `normalize_path`, `normalize_event`, `is_ignored_path`, `build_ignore_prefixes`, `_safe_name`, `_escape_controls`, `_final_token`, `_access_from_open`, `EVENT_CLASSES`, `NATIVE_MODULES`, `NATIVE_SUFFIXES`, `STDLIB`, `DEV_NULL_PATHS`, `SECRET_ENV_RE`, and `CREDENTIAL_PATH_RE`. Define one high-leverage interface:

```python
class CapabilityNormalizer(Protocol):
    def normalize(self, event: str, args: tuple[Any, ...]) -> NormalizedEvent: ...
```

`NormalizedEvent` should be a frozen `dataclass` or named tuple exposing `capabilities`, `timing`, `native_detected`, and `note`. The interface exists to make test doubles, future event adapters, and hook dispatch explicit; it does not require a class explosion. The hook calls one method and reads four fields. Keep the module free of `json`, `tempfile`, `time`, filesystem writes, and `platform`.

**Benefits:** The normalization rules gain locality: every token rule lives where event handling lives. A test can construct a context and call `normalize` without importing rendering or ledger code. `EVENT_CLASSES` becomes a normalization policy rather than a global used by both the hook and receipt construction. The runner’s `Observer` stops knowing about `core.MAX_CAPABILITIES` and `core.EVENT_BUDGET` except through constructor injection.

**Before/after module sketch:**

```python
# before: capdiff/core.py
def normalize_event(event, args, ctx):
    timing = EVENT_CLASSES.get(event)
    ...
    if event == "open":
        ...
    return caps, timing, native, note
```

```python
# after: capdiff/normalization.py
@dataclass(frozen=True)
class NormalizedEvent:
    capabilities: tuple[str, ...]
    timing: str | None
    native_detected: bool
    note: str

class CapabilityNormalizer:
    def __init__(self, root, home, ignored): ...
    def normalize(self, event, args) -> NormalizedEvent: ...
```

**Strength badge: Strong.** This is the highest-leverage split because it isolates the only logic directly constrained by two frozen tables and the audit-hook safety comments.

### 2. Introduce a `capdiff.ledger` module with explicit append, read, and verification interfaces

**Files:** `capdiff/ledger.py` (new), `capdiff/core.py` (facade), plus new tests using a temporary `state_dir`.

**Problem:** `core.py` lines 513–673 combine path location, atomic IO, hash chaining, ledger verification, approval lookup, receipt validation, and actor identity. `append_ledger` re-reads the entire ledger, rebuilds all JSON, and rewrites it atomically on every call. The function is both non-incremental and non-atomic with respect to concurrent runners. Two processes can each read the same tail hash, build competing replacements, and one overwrite the other’s record. The ledger’s correctness invariants are also hard to test because the only current seam is the real filesystem.

**Solution:** Move `state_dir`, `ledger_path`, `receipts_dir`, `env_sidecar_path`, `read_ledger`, `record_hash`, `append_ledger`, `find_approval`, `approval_is_valid`, `load_receipt`, `save_receipt`, `LedgerError`, and `default_actor` into `capdiff.ledger`. Define a narrow interface:

```python
class Ledger(Protocol):
    def append(self, kind, payload, actor) -> LedgerRecord: ...
    def read(self) -> list[LedgerRecord]: ...
    def find_approval(self, digest) -> LedgerRecord | None: ...

class ReceiptStore(Protocol):
    def load(self, label) -> dict: ...
    def save(self, receipt) -> Path: ...
```

Keep `append_ledger` as a compatibility wrapper that constructs the default `Ledger`. The default implementation should expose an optional filesystem adapter:

```python
class FileSystem(Protocol):
    def read_text(self, path) -> str: ...
    def write_atomically(self, path, contents, *, mode, secure_parent) -> None: ...
```

In tests, provide an in-memory `FileSystem`. Do not change the external behavior of `atomic_write`, but move it to a private helper and give it a single caller interface.

**Concurrency fix:** Replace full-file rewrite with append-only line writes. Open the ledger in append mode, acquire an `fcntl.LOCK_EX` on POSIX, write one canonical JSON line, and release the lock. On Windows, use `msvcrt.locking` or document the unsupported concurrency guarantee explicitly. This changes only the *mechanism*; the observable JSONL record format, trailing newline, canonical line, hash chain, and error messages remain identical. A reader must still validate the chain, so a torn concurrent replacement remains impossible; an append race becomes a serialized committed record instead of lost history.

This is not security theater: it addresses actual history loss, not an imagined attacker. The ledger remains defense in depth around auditable behavior; it still cannot establish a security boundary.

**Before/after module sketch:**

```python
# before: capdiff/core.py
def append_ledger(root, kind, payload, actor):
    records = read_ledger(root)
    ...
    text = "".join(canonical_json(r) + "\n" for r in records + [record])
    atomic_write(ledger_path(root), text)
    return record
```

```python
# after: capdiff/ledger.py
class DefaultLedger:
    def __init__(self, fs, root): ...
    def append(self, kind, payload, actor):
        with self._open_append_locked() as handle:
            handle.write(canonical_json(record) + "\n")
```

**Strength badge: Strong.** This is the clearest depth opportunity and directly fixes the first concrete defect. It must be followed by full-ledger JSON golden tests; the current suite does not lock `append_ledger` output.

### 3. Create a `capdiff.runtime` adapter that owns process, hook, policy, and artifact boundaries

**Files:** `capdiff/runtime.py` (new), `capdiff/_runner.py` (slimmed to thin process bootstrap), `capdiff/policy.py` (small adapter), and tests.

**Problem:** `_runner.py` is not a shallow module despite its name. It parses argv, computes paths, builds ignored prefixes, loads a baseline policy, mutates `os.environ`, writes the private env sidecar, installs and confirms the audit hook, runs the target, maps exceptions to exit codes, and writes the receipt. These concerns have different reasons to change and different safety requirements. Environment scrubbing is a process-level control performed in a function otherwise presented as an execution adapter. `Observer` also duplicates normalization output handling and policy-membership logic that should be supplied from outside.

**Solution:** Split the runner into three collaborators:

1. `runtime.py`: `install_hook`, `confirm_boot`, `run_target`, and result mapping. This module knows about `sys.addaudithook`, `sys.audit`, `runpy`, hook lifecycle, and exception types—not policy files or artifact directories.
2. `policy.py`: load baseline JSON, validate schema minimally, construct a frozen policy set, decide whether an observed capability is permitted, and scrub the environment. Environment scrubbing stays inside `policy.py` because it is a concrete enforcement action, but it must run before hook installation and must be separately testable.
3. `_runner.py`: a thin orchestrator with `parse_args` and `main`. It creates the context, asks `policy.py` to prepare enforcement, asks `runtime.py` to observe execution, asks `core.build_receipt` for the receipt, and asks `ledger.save_receipt` to persist it.

The key seam is a `RuntimeObserver` interface:

```python
class RuntimeObserver(Protocol):
    def observe(self, event, args) -> None: ...
    def deny(self, capability) -> Exception: ...
    def result(self) -> ObservationResult: ...
```

`ObservationResult` should carry capabilities, counts, suppression count, budget state, native detection, denial, and notes. It must not carry rendering preferences or CLI text. The orchestrator maps that result to exit codes and messages. This makes denial behavior, budget behavior, and boot confirmation independently testable without spawning a child process.

**Before/after module sketch:**

```python
# before: capdiff/_runner.py
class Observer:
    def hook(self, event, args):
        ...
        if self.mode == "enforce" and timing == "pre":
            for cap in caps:
                if cap not in self.policy:
                    raise core.CapabilityDenied(...)
```

```python
# after: capdiff/runtime.py
class RuntimeObserver:
    def __init__(self, normalizer, policy, budget, clock): ...
    def hook(self, event, args): ...
    def result(self) -> ObservationResult: ...
```

**Strength badge: Strong.** This candidate fixes the second and third defects and gives the audit hook a real seam without changing its external behavior.

### 4. Move text, HTML, and SVG rendering into a deliberately shallow `capdiff.render` module

**Files:** `capdiff/render.py` (new), `capdiff/core.py` (facade). No behavior changes.

**Problem:** `core.py` lines 690–792 mix a global security-boundary disclaimer, plain-text layout, HTML document assembly, raw string HTML escaping, and SVG geometry. This is not a deep domain model; it is a collection of output contracts. Keeping it in `core` makes the monolith harder to scan and ties string-formatting bugs to capability-analysis changes.

**Solution:** Move `BOUNDARY`, `render_text_diff`, `render_html_diff`, `render_badge`, and `_html_escape` into `capdiff/render`. Keep `_html_escape` private. Make the renderers accept only the same `diff_receipts` result shape. Do not introduce a template engine, markup library, or Jinja dependency; that would violate the stdlib-only rule and add versioned output risk.

The module remains shallow by design. Its value is locality: reviewers changing capability semantics do not touch string assembly, and reviewers changing HTML do not load `hashlib`, `EVENT_CLASSES`, or `atomic_write`. This is worthwhile only because the suite locks the exact bytes of all three outputs.

**Before/after module sketch:**

```python
# before: capdiff/core.py
def render_html_diff(result):
    return "<!doctype html>...%s..." % (...)
```

```python
# after: capdiff/render.py
BOUNDARY = "..."
def render_text_diff(diff): ...
def render_html_diff(diff): ...
def render_badge(diff): ...
```

**Strength badge: Worth exploring.** It improves navigation and separation, but should be done only alongside the stronger normalization and ledger splits; otherwise it becomes cosmetic.

### 5. Narrow `capdiff.cli` to command orchestration and one domain interface

**Files:** `capdiff/cli.py` only, plus a new `capdiff/workflow.py` containing command implementations.

**Problem:** `cli.py` knows `subprocess`, `json`, label validation, ledger payload shapes, policy paths, approval prompts, and all eight commands. It imports `core` directly and reaches into `core.state_dir`, `core.append_ledger`, `core.capability_digest`, `core.atomic_write`, `core.env_sidecar_path`, and `core.Path`. This couples argparse parsing to persistence and makes it impossible to test commands against a fake filesystem or fake child runner.

**Solution:** Create a `Workflow` interface and move each command’s body into `workflow.py`:

```python
class Workflow(Protocol):
    def record(self, label, target, root) -> CommandResult: ...
    def run(self, baseline, target, root, allow_unapproved, allow_native) -> CommandResult: ...
    def approve(self, label, actor, yes, allow_native, threshold_low) -> CommandResult: ...
    def gate(self, baseline, candidate, root) -> CommandResult: ...
    def report(self, old, new, format, out, root) -> CommandResult: ...
```

`CommandResult` should contain exit code, stdout, and stderr, while `cli.py` retains `argparse`, `subprocess`, terminal prompting, and printing. `workflow.py` should depend on `Ledger`, `ReceiptStore`, `Runtime`, and `Render` interfaces, not directly on `core.Path` or `os.chmod`. Provide a default factory so `cli.py` changes minimally.

This is not a recommendation to build a service layer. The point is to stop CLI code from reaching through the monolith. The commands retain their exact option names and exit codes.

**Strength badge: Worth exploring.** It has less immediate leverage than candidates 1–3 but prevents the new modules from becoming merely internal folders while `cli.py` remains the real integration surface.

### 6. Create a package-level compatibility facade before moving any implementation

**Files:** `capdiff/core.py`, `capdiff/__init__.py`.

**Problem:** External code and tests import many names directly from `capdiff.core`. A rename-and-move refactor would require coordinated edits and risks breaking the suite or undocumented consumers.

**Solution:** Turn `capdiff/core.py` into a facade immediately, before moving behavior:

```python
from capdiff.normalization import (
    normalize_path,
    normalize_event,
    is_ignored_path,
    build_ignore_prefixes,
    EVENT_CLASSES,
)
from capdiff.ledger import (
    append_ledger,
    read_ledger,
    find_approval,
    approval_is_valid,
    load_receipt,
    save_receipt,
    LedgerError,
)
from capdiff.render import render_text_diff, render_html_diff, render_badge, BOUNDARY
from capdiff._receipt import build_receipt, capability_digest, severity, canonical_json
```

Preserve every name, default argument, exception identity, and module docstring. Add `import warnings` only if an explicit deprecation becomes necessary; in this refactor, silent identity re-exports are preferable because the goal is zero observable change. `capdiff.__init__` should continue exposing only `__version__`.

**Benefit:** This candidate costs little and makes the other five safe. It also converts `capdiff.core` from a monolith into a documented integration seam.

**Strength badge: Strong.** It is a prerequisite, not an optional improvement.

## Concrete defects and friction points

### Defect 1 — `append_ledger` rebuilds and rewrites the full ledger, with unsafe concurrent append behavior

`core.py` lines 610–624 read every existing record, compute the new tail, serialize all records again, and atomically overwrite the ledger file. This is O(n) per append and prevents `ledger.jsonl` from being a true append-only record stream. It also creates a race: two processes can read the same chain, each append one record, and the second atomic replace deletes the first. `read_ledger` is called twice on the enforcement path as well.

Candidate 2 fixes this by introducing a `Ledger` interface with a locked, append-only file adapter. It must preserve the line format and validation semantics. This is not “make the ledger a database”; it is the minimum change needed for the ledger’s stated append-only property to survive concurrent runs.

### Defect 2 — `_runner.py` mutates the live environment inside a function named after policy loading

`_runner.py` lines 138–157 load a JSON baseline, then iterate `os.environ.keys()` and remove every name not in the baseline allowlist. This is the strongest control in the system, and it belongs to a named policy boundary—not hidden after a JSON decode in the runner. It also mixes IO failure, schema assumptions, and destructive process mutation. A test must launch a child process to observe whether scrubbing works.

Candidate 3 moves the logic into a `policy.prepare_environment` function that accepts an environment mapping and returns the scrubbed mapping plus the allowlist policy. In the real runner, the mapping is `os.environ`; in tests, it is a plain dict. This makes the actual effect inspectable and prevents future authors from moving additional ambient state mutation into the runtime module.

### Defect 3 — `Observer.hook` duplicates normalization, timing, and enforcement policy

`_runner.py` lines 45–77 reimplements event selection, budget accounting, capability set insertion, native detection, and enforcement decisions. The hook knows about `core.EVENT_BUDGET`, `core.MAX_CAPABILITIES`, `core.normalize_event`, and `core.CapabilityDenied`. It also appends `native` notes while the normalizer already communicates native detection through its return value. Any future change to the event contract requires editing both modules.

Candidate 1 plus candidate 3 replaces this with a `CapabilityNormalizer` and `RuntimeObserver` pair. The hook becomes one call to `observer.observe(event, args)`. Budget semantics remain identical, including the limit of `MAX_CAPABILITIES` distinct capabilities and the `EVENT_BUDGET` event cutoff. Tests can supply a fake normalizer to verify that enforcement is driven by normalized timing and policy membership, not by hidden event strings.

### Defect 4 — duplicate path and token logic between `normalize_path` and event branches

`core.py` lines 257–276 and 347–365 both compute a literal absolute path, apply `os.path.isabs`, `os.path.join`, `os.path.normpath`, and `replace(os.sep, "/")`, then call `is_ignored_path`, then call `normalize_path`. This is not merely repetitive: it is two parallel implementations of the hook’s literal-path rule. A future change to one branch can silently change ignore behavior while the other branch continues to work.

Candidate 1 should expose a single internal helper such as `_literal_abs(path, root)` and use it in both `open` and filesystem-event handling. The helper must preserve current `os.sep` handling and existing tokenization so the frozen `paths.txt` and `event_normalization.txt` remain identical.

### Defect 5 — ledger and receipt validation duplicate digest policy

`core.py` lines 627–672 implement two different ways to check an approval or receipt against a digest. `find_approval` searches for a matching approval payload, while `approval_is_valid` repeats digest comparison and adds version constraints. `load_receipt` recomputes `capability_digest` with `allow_native` and `normalizer_version` pulled from the receipt. This is not wrong, but the conditions are scattered and only `approval_is_valid` is visible in the CLI’s enforcement path.

Candidate 2 should consolidate the logic into explicit functions: `Approval.matches(receipt)` and `Receipt.validate_own_digest()`. Their outputs must remain identical. This is an AI-navigability improvement only: the facade preserves the old names and `cli.py` keeps calling `core.approval_is_valid`.

### Defect 6 — `cli.py` encodes ledger payloads and approval semantics

`cli.py` lines 62–67 and 220–228 build ledger payloads inline, deciding which fields are worth recording and what an approval means. `cmd_run` also contains a second enforcement comparison after the child exits. That is correct, but the “primary gate” comment is distant from both the hook policy and `approval_is_valid`.

Candidate 5 moves command payloads into `workflow.py`, where they can be tested against a fake ledger. The post-run gate stays explicit and must remain consistent with the runner’s hook gate. No CLI output wording should change unless a new behavioral bug is discovered and frozen tests are updated.

### Defect 7 — `core.py`’s `Path` and `atomic_write` are imported through two different call styles

`cli.py` uses both `core.atomic_write(core.Path(out), ...)` and `core.Path(out).is_file()`. The module exposes `Path` indirectly through `from pathlib import Path`, while `atomic_write` takes a `Path`. This is minor, but it shows that the monolith’s filesystem boundary is unnamed. `core.Path` should not become a public API. Candidate 2 centralizes filesystem effects and exposes only the `FileSystem` adapter and `Ledger`/`ReceiptStore` interfaces.

## Proposed architecture after refactor

```text
capdiff/
  __init__.py           # __version__ only
  __main__.py           # unchanged entry point
  cli.py                # argparse, subprocess, terminal prompts, output
  workflow.py           # command orchestration against domain interfaces
  _runner.py            # thin child-process bootstrap
  core.py               # COMPATIBILITY FACADE: no new logic
  normalization.py      # pure lexical normalization; no IO
  runtime.py            # audit hook, observation result, target execution
  policy.py             # baseline loading, capability policy, env scrubbing
  ledger.py             # ledger/record/receipt persistence and verification
  receipts.py           # receipt construction and digest (if split from core)
  render.py             # text/HTML/SVG; no capability analysis
  fs.py                 # stdlib-only filesystem adapter for tests
  _clock.py             # monotonic/testable time source
```

This layout is not an invitation to create one module per function. `fs.py` and `_clock.py` may be small enough to live inside `ledger.py` and `runtime.py` respectively. The governing rule is: a module exists only when it has a distinct interface, failure model, or test boundary.

Dependencies should form a directed acyclic graph:

```text
cli -> workflow -> runtime, policy, ledger, render
_runner -> runtime, policy, normalization, ledger
workflow -> normalization, ledger, render
runtime -> normalization
ledger -> receipts
render -> (pure)
normalization -> (pure)
```

`render` must not import `normalization`, `ledger`, or `runtime`. `normalization` must not import any of them. `ledger` may import receipt helpers but not the runner. Any cycle indicates that a shared domain concept—most likely the receipt/diff schema—needs an explicit, frozen home.

## Compatibility facade: zero changes to `cli.py` and `_runner.py`

After the refactor, `capdiff/core.py` should contain no new decision logic, but must remain import-compatible. It re-exports:

- Functions: `canonical_json`, `sha256_text`, `short_hash`, `normalize_path`, `is_ignored_path`, `build_ignore_prefixes`, `normalize_event`, `severity`, `capability_digest`, `build_receipt`, `diff_receipts`, `state_dir`, `ledger_path`, `receipts_dir`, `env_sidecar_path`, `atomic_write`, `record_hash`, `read_ledger`, `append_ledger`, `find_approval`, `approval_is_valid`, `load_receipt`, `save_receipt`, `default_actor`, `render_text_diff`, `render_html_diff`, `render_badge`.
- Constants: `SCHEMA_VERSION`, `NORMALIZER_VERSION`, `GENESIS`, `EVENT_BUDGET`, `MAX_CAPABILITIES`, `EXIT_OK`, `EXIT_ERROR`, `EXIT_USAGE`, `EXIT_ESCALATION`, `EXIT_DENIED`, `EXIT_LEDGER`, `EXIT_CONFIDENCE`, `EVENT_CLASSES`, `DEV_NULL_PATHS`, `SECRET_ENV_RE`, `CREDENTIAL_PATH_RE`, `NATIVE_SUFFIXES`, `NATIVE_MODULES`, `STDLIB`, `BOUNDARY`.
- Exceptions: `CapabilityDenied`, `LedgerError`, `UsageError`.

`cli.py` and `_runner.py` should compile, import, and execute unchanged. Their use of `core.Path`, `core.atomic_write`, `core.EXIT_*`, `core.CapabilityDenied`, `core.UsageError`, and `core.LedgerError` must continue to work. The runner’s calls to `core.normalize_event(event, args, ctx)`, `core.MAX_CAPABILITIES`, `core.EVENT_BUDGET`, and `core.build_ignore_prefixes` must keep identical semantics.

Do not introduce deprecation warnings during this refactor. A warning is an observable behavior change and would itself fail the brief. Do not rename the current functions to “internal” names and create wrappers with subtly different defaults. Preserve exact positional and keyword signatures.

## Required verification strategy

Freezing golden files is a valuable lock on pure transformations, but it is not a complete refactor gate. The following tests must pass before any candidate is accepted:

1. `python -m pytest tests/golden/` must pass byte-for-byte. This is mandatory and non-negotiable.
2. Add a full-receipt golden test: build a receipt with `core.build_receipt`, then compare its canonical JSON to a frozen artifact. The current suite compares only diff outputs, not the entire receipt. This closes a major behavior gap.
3. Add ledger record golden tests: freeze the canonical JSON line for a known `append_ledger` record, including `seq`, `prev`, and `hash`. Add a second test that freezes a multi-record ledger file. This makes the proposed append-only concurrency fix honest.
4. Add a property test that constructs arbitrary capability sets and asserts `capability_digest` stability, commutativity, and idempotency.
5. Add `Observer` tests using a fake `CapabilityNormalizer`. Verify budget cutoff, duplicate suppression, native detection, pre-event denial, post-event non-denial, and `capdiff.boot` confirmation.
6. Add policy tests using a dict environment. Verify that all non-allowed names are removed and that the exact allowlist determines the result.
7. Add a filesystem concurrency test using two threads or processes and a locked file adapter. It must demonstrate that both records are preserved after the refactor; the current behavior may lose a record and is therefore unsuitable as a post-refactor acceptance test without a recorded baseline.
8. Run the CLI tests with a fake `Workflow` adapter to verify that exit codes, prompts, output text, and subprocess invocation remain stable.
9. Add a contract test asserting that every name listed in this review remains accessible from `capdiff.core`.

The suite must be executed on both POSIX and Windows if the project supports Windows. `atomic_write` and the new lock adapter use platform-specific calls. Freezing one platform’s output does not validate the other.

## Rejected and explicitly non-goals

The following changes are rejected:

- **Replace `atomic_write` with a third-party atomic-file library.** It adds a dependency and changes the audited code path. The current `mkstemp`/`fsync`/`os.replace` implementation is sufficient and must remain stdlib-only.
- **Use a SQLite, LMDB, or journaled-database ledger.** This changes file format, introduces a dependency or versioned binary format, and exceeds the project’s needs. The JSONL chain is the product’s stated model.
- **Add JWTs, signatures, TPM binding, or “tamper-proof” claims.** The ledger already has a hash chain. These additions would be security theater without a defined trust anchor and would change the receipt schema and frozen outputs.
- **Introduce Jinja, Marko, Markdown, Rich, or an HTML templating engine.** The frozen HTML and SVG are exact byte contracts. A template engine would create a high-risk output drift for no architectural benefit.
- **Add pluggy, dependency injection containers, or an abstract base class hierarchy.** The project has a handful of seams. Explicit protocol adapters are enough. A plugin system would be a speculative framework in search of a requirement.
- **Make `cli.py` call `workflow` methods dynamically by name.** The current explicit `set_defaults(func=...)` is easy to read. Reflection would obscure command routing without improving depth.
- **Rename `core.py` to something vague such as `api.py` or `services.py`.** This would discard a meaningful historical name and break the compatibility facade’s conceptual anchor.
- **Move `BOUNDARY` into a configuration file.** It is a security disclaimer tied to frozen HTML/SVG output. Loading it from disk changes rendering and introduces a new failure mode.
- **Change timestamp precision or timezone formatting.** The suite does not currently lock receipt timestamps, but `build_receipt` does. Either freeze a representative timestamp explicitly or retain `time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())`. Do not silently make time testable by changing output.

## Recommendation and sequencing

Implement the refactor in six small, independently revertable phases rather than one large move:

1. **Facade first.** Create the intended modules as empty re-export shells if needed, then move pure code only after the suite passes.
2. **Normalization.** Extract `normalization.py`, add direct unit tests, and verify the two golden tables. This is the safest and highest-value phase.
3. **Rendering.** Extract `render.py`. Verify all three byte-exact output tests.
4. **Receipt construction.** Extract `receipts.py` if needed, and add full-receipt golden tests.
5. **Ledger.** Introduce `Ledger`, `FileSystem`, frozen record tests, and the append-only lock. Keep the old `append_ledger` as a facade during the transition.
6. **Runtime and CLI.** Split `_runner.py` into `runtime.py` and `policy.py`, then create `workflow.py`. Keep `cli.py`’s public behavior unchanged.

Do not merge any phase that changes a golden file. If a file must change, that is a behavior modification and requires an explicit change-request process outside this refactor. If a golden file is discovered to encode a bug, fix the bug first, regenerate the artifact as part of that change, and only then resume architecture work.

The architecture’s central risk is not depth but contract leakage. The project has wisely frozen behavior before refactoring; it must now freeze the remaining IO and persistence contracts before changing them. Done in this order, the refactor makes normalization, enforcement, and ledger integrity independently testable while preserving the exact public behavior of `capdiff/core.py`, `capdiff/_runner.py`, and `capdiff/cli.py`.

## Sources

[1] Local file: `/data/workspace/capdiff/capdiff/core.py`  
> `def normalize_event(event, args, ctx):` … `Returns (caps, timing, native_flag, note).`

[2] Local file: `/data/workspace/capdiff/capdiff/_runner.py`  
> `for cap in caps:` … `if self.mode == "enforce" and timing == "pre":` … `raise core.CapabilityDenied(...)`

[3] Local file: `/data/workspace/capdiff/capdiff/cli.py`  
> `core.append_ledger(root, "receipt", {"label": args.label, "capability_digest": ...}, core.default_actor())`

[4] Local file: `/data/workspace/capdiff/tests/test_characterization.py`  
> `self.assertEqual(value, self._gold(name))`

[5] Local file: `/data/workspace/capdiff/scripts/freeze_golden.py`  
> `Do not re-run this script after refactoring: that would erase the evidence that behavior was preserved.`

[6] Local file: `/data/workspace/capdiff/tests/golden/event_normalization.txt`  
> `import_native|[["native:import:ctypes","import:ctypes"],"pre",true,"arbitrary native execution module imported"]`

[7] Local file: `/data/workspace/capdiff/tests/golden/diff_json.txt`  
> `{"added":["file:read:$ABS/etc/hostname","net:dns:example.com:443",...],"by_severity":{"high":[...]}}`

[8] Local file: `/data/workspace/capdiff/tests/golden/diff_html.txt`  
> `<title>capdiff report</title>`

[9] Local file: `/data/workspace/capdiff/capdiff/__init__.py`  
> `__version__ = "0.1.0"`

[10] Local file: `/data/workspace/capdiff/capdiff/__main__.py`  
> `from capdiff.cli import main`
