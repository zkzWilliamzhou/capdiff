# capdiff threat model (pre-implementation)

Scope: a stdlib-only Python 3.10+ CLI that runs a target in-process via
`runpy.run_path` after `sys.addaudithook`, normalizes audit events into
capability tokens, writes JSON receipts, keeps a hash-chained ledger, and can
abort unapproved pre-action events. No root, containers, kernel modules,
daemon, cloud service, or API key.

The correct claim is **auditability and policy comparison**, not confinement.
capdiff is not a kernel reference monitor, MAC layer, seccomp filter,
namespace, container or process boundary. Even for non-malicious code,
normalization bugs can create false positives. Against malicious in-process
code, non-bypassability cannot be established.

## STRIDE

| ID | Category | Attack | Mitigation implemented |
|---|---|---|---|
| S1 | Spoofing | Target reuses an old `ledger.jsonl` or fabricates an approval record | Canonical record hashing, exact key set, `seq` and `prev` checks, schema/normalizer version checks on approvals, sealed head anchor |
| T1 | Tampering | Target deletes `.capdiff/`, truncates the chain, or edits a receipt | `verify` recomputes every hash, validates all receipt self-digests, compares the head anchor, and fails with exit 5. Missing ledger fails `verify` unless `--allow-empty` |
| T2 | Tampering | Target shadows capdiff modules or edits `sys.path` | Hook installed before target import; capdiff paths resolved from `__file__`; capdiff imports are ignored by the normalizer. Not a complete defense against same-process code |
| R1 | Repudiation | A network call happened before hook installation or through `getaddrinfo` | Boot confirmation event; DNS recorded as a separate `net:dns` capability; `confidence: error` when boot is unconfirmed |
| I1 | Information disclosure | Env values or argv secrets land in `.capdiff/` | Names-only digest in receipts, private `0600` sidecar, argv hashed, `.capdiff/` gitignored |
| I2 | Information disclosure | DNS exfiltration via long subdomain labels | Long/high-label names produce a note; DNS is a separate capability from connect |
| D1 | Denial of service | High-volume audit events make the hook slow | Hook is allocation-light, bounded (`EVENT_BUDGET`, `MAX_CAPABILITIES`), performs no I/O, and uses a preallocated opaque fallback |
| E1 | Elevation of privilege | `ctypes`, C extension, or native `os.open` bypasses events | Detected and marked `confidence: low`; approval and gate refuse unless an approved `allow_native` baseline exists. **Unfixable at this layer** |

## Named bypasses

| Bypass | Status | Handling |
|---|---|---|
| C extensions / `ctypes` / native syscalls | Unfixable at this layer | Detect, lower confidence, deny approval |
| `importlib` tricks, custom meta path | Partially reducible | Boot-time install; native modules flagged |
| Target calling `sys.addaudithook` or monkey-patching | Partially reducible | Hooks cannot be removed through the public API; capdiff objects are not exposed to the target namespace. Same-process code can still interfere with process state |
| Deleting or rewriting `.capdiff/` | Detectable, not preventable | Chain + anchor + receipt self-digests; fail closed |
| `open` with fd / `PathLike` / opaque object | Fixed | Integer fds and unknown objects become opaque tokens; `__fspath__` is never called on untrusted objects |
| Symlink / traversal / TOCTOU | Unfixable at this layer | Purely lexical normalization; documented as such; no prefix matching is presented as access control |
| Env values leaking | Fixed | No values anywhere; names only in private files |
| `getaddrinfo` vs `connect` | Fixed | Separate capability classes; connect approval never grants DNS |
| Subprocess argv injection | Fixed | Executable basename + hashed argv; string-form argv flagged as shell |
| Post-action audit events | Fixed by classification | Only `pre` events feed fail-closed denial; `post` events are observations |

## Event timing classes

Only events marked `pre` in `EVENT_CLASSES` may be denied from the hook:
`open`, `os.remove`, `os.rename`, `os.mkdir`, `os.rmdir`, `os.listdir`,
`os.scandir`, `os.chmod`, `subprocess.Popen`, `os.system`, `socket.connect`,
`socket.getaddrinfo`, `import`, `ctypes.dlopen`.

`os.stat`, `exec`, and `compile` are `post`: observed, never presented as
prevented. Unknown events are recorded opaquely, never coerced into an
approval rule.

## Required README wording

The security-boundary paragraph in `SECURITY.md` and `BOUNDARY` in
`capdiff/render.py` both state that capdiff is not a sandbox and that native
code, non-Python children, and already-executed operations are outside the
observation boundary. This text appears in every text diff, HTML report, CLI
`show`, approval prompt, and CI failure.

## Top tests demanded by this model

1. Native import drops confidence and blocks approval (`test_native_code_drops_confidence_and_blocks_approval`).
2. Untrusted `__fspath__` is never invoked (`test_untrusted_dunders_are_never_invoked_by_the_normalizer`).
3. Post-action events are never denied; pre-action events are (`test_post_action_events_are_never_denied`, `test_pre_action_events_are_denied`).
4. Env values and names never enter public receipts (`test_env_values_and_names_never_enter_receipts`).
5. A swallowed `PermissionError` still yields exit 4 (`test_swallowed_denial_still_yields_exit_4`).
6. Missing env sidecar fails closed (`test_missing_env_sidecar_fails_closed`).
7. Ledger tampering, reordering, truncation and concurrent appends are detected (`tests/test_ledger.py`).
8. HTML escaping and low-confidence badges prevent false assurance (`test_html_escapes_capability_strings`, `test_badge_never_claims_clean_on_low_confidence`).

## Rejected as security theater

- A local MAC or "signature" on approvals without an external trusted key: a
  same-user process can compute it too. The ledger says `actor_claimed: true`
  instead.
- Claiming the audit hook is a sandbox.
- Resolving symlinks inside the audit hook to "fix" TOCTOU: it adds I/O to the
  hot path and still cannot close the race.
- Adding a kernel dependency to a zero-config tool.
