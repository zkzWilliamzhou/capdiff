# Security policy

## The boundary, stated first

**capdiff is an auditable behavior-diff tool, not a sandbox or a security
boundary.**

It installs a CPython audit hook in the same process as the target, records
normalized capability observations, compares them, and can abort documented
pre-action audit events that are absent from an approved baseline. It does not
confine the target.

The word "sandbox" must not appear in marketing copy, CI success messages, or
release notes as a description of what capdiff provides.

## What capdiff can guarantee

- It installs a Python audit hook before executing the target, and confirms the
  hook responded to a boot event. If confirmation fails, the run is marked
  `confidence: error` and cannot be approved.
- It records which documented audit events fired during one run, with
  deterministic canonical serialization.
- It computes a SHA-256 digest over the canonical capability set plus the
  schema version, normalizer version, native policy, symlink policy and DNS
  policy. Any change to that input changes the digest.
- It detects modification, reordering, or duplication of retained ledger
  records through a hash chain and a sealed head anchor.
- It refuses to report a clean run when confidence is not `high`, when native
  code was observed without an approved `allow_native` policy, when the ledger
  fails verification, or when the runner produced no receipt.

## What capdiff cannot guarantee

- It cannot prevent native extensions, `ctypes`, C libraries, `os.open` from
  native code, or any other path that bypasses Python-level audit events.
- It cannot observe code that runs before the hook is installed, including
  `sitecustomize`, `.pth` files, and interpreter startup.
- It cannot cover non-Python child processes. A subprocess is recorded as a
  capability; its own behavior is not observed.
- It cannot close symlink or TOCTOU races. Path normalization is deliberately
  lexical so the audit hook never touches the filesystem.
- It cannot prove that a clean diff means the program has no unexercised
  capabilities. One run is one sample.
- It cannot prove a human approved anything. `--yes` is a claim by the calling
  process; `--actor` is an unauthenticated string recorded as
  `actor_claimed`.
- It cannot prevent a process running as the same user from deleting or
  rewriting `.capdiff/`. Use OS-level isolation when the target is untrusted.

CPython's documentation states that audit hooks are primarily for collecting
information and are not suitable for implementing a sandbox; malicious code can
trivially bypass hooks installed through `sys.addaudithook`. capdiff agrees
with that statement and repeats it in every report and CI failure message.

## Confidence levels

| Level | Meaning |
|---|---|
| `high` | Boot confirmed, no native code, no opaque tokens, budget not exceeded, ledger valid |
| `medium` | One or more arguments required fallback normalization |
| `low` | Native code observed, budget exceeded, version mismatch, or unresolved paths |
| `error` | Hook installation unconfirmed, target failed, or capability denied |

`capdiff gate` passes only on `high` confidence unless an approved
`allow_native` baseline is in force. It never passes on `error`.

## Native code

If `import` reports a shared object, a native extension, `ctypes`, `cffi`, or a
`ctypes.dlopen` event, capdiff prints:

```
capdiff: native-code execution was observed. capdiff cannot confine native code.
Confidence is low, and approval is denied unless allow_native=true is explicitly
set in a reviewed baseline.
```

Such a receipt cannot be approved without `--allow-native`. `capdiff run
--allow-native` is rejected when the approved baseline has `allow_native=false`.

## Privacy

- Environment variable **values** never appear in receipts, reports or the
  ledger. Environment **names** appear only in two private `0600` files inside
  `.capdiff/` (the env sidecar and the enforcement policy) and as an opaque
  digest in the public receipt.
- Subprocess argv and shell commands are hashed, never stored verbatim.
- `.capdiff/` is created `0700`; state files are `0600`.
- `atomic_write(..., secure_parent=False)` is used for user-supplied report
  paths. capdiff never chmods a directory it does not own.
- HTML and SVG renderers escape every interpolated capability token. Capability
  tokens escape control characters and are length-bounded.
- `.capdiff/` is gitignored. Do not commit it.

## Ledger limits

The ledger is an append-only-by-convention JSONL chain. Each record contains
`seq`, `type`, `ts`, `actor`, `payload`, `prev`, and `hash`. Verification
recomputes every hash and checks chain continuity.

A hash chain detects modification of *retained* records. It cannot detect
truncation of its own tail. capdiff therefore writes `ledger.head` after each
append and `capdiff verify` compares the current head against it. That anchor
is only useful if it is stored out of band: a CI secret, an artifact from a
previous job, or a signed external record. A same-user process can rewrite
both files.

Writers are serialized with an `flock` on POSIX. On Windows, where `fcntl` is
unavailable, concurrent writers are not serialized; do not run concurrent
`capdiff record` jobs in the same root there.

capdiff chmods its state directory to `0700` and its state files to `0600`.
Some mounted filesystems silently ignore `chmod`. `capdiff` detects this and
prints a warning on `record`, `run` and `verify`; it does not claim privacy it
cannot deliver. Move the project to a filesystem that honors file modes, or
restrict the directory with OS-level controls.

## Threat model

The full STRIDE-style pre-implementation threat model is in
[docs/THREAT_MODEL.md](docs/THREAT_MODEL.md). It covers native-code bypass,
import-time races, ledger forgery, environment leakage, DNS exfiltration,
subprocess argv injection, symlink/TOCTOU, and post-action events.

## Reporting a vulnerability

Open an issue with a minimal reproduction. Do not include secrets, credentials,
or private repository content. If the issue concerns a bypass of the audit
hook, include the CPython version and the exact event sequence, because
coverage is version-dependent.
