# capdiff

**See what a Python program actually reached for. Diff two runs. Make a human sign the exact set.**

```console
$ pip install -e .
$ capdiff record before -- python3 examples/demo/app.py
$ capdiff record after  -- python3 examples/demo/app_upgraded.py
$ capdiff diff before after

capdiff  before -> after
confidence: high   max severity: high

  HIGH (3)
    + net:dns:example.com:443
    + proc:exec:sh
    + proc:argv:f1aaab0cd18d8e47
  MEDIUM (1)
    + file:read:$ABS/etc/hostname
```

A dependency update, a prompt injection, or a refactor changed what the program
can touch. Nothing in the changelog said so. capdiff shows the delta in one
command, and `capdiff gate` fails CI until a person approves the exact new
capability set.

**capdiff is an auditable behavior-diff tool, NOT a sandbox or security boundary.**
Read [SECURITY.md](SECURITY.md) before relying on a passing gate.

---

## Why this exists

AI coding agents make output cheap and review expensive. A program can gain a
network call, a new subprocess, or a read outside the project root between two
commits, and the diff still looks like a routine clean-up. Static dependency
scanners describe what a package *could* do. capdiff records what a run *did*
do, under CPython audit events, then compares two observations.

The gap we could not find a direct equivalent for, within a bounded search on
2026-11-10: one installable, zero-config, stdlib-only CLI that derives a
normalized runtime capability receipt, diffs two receipts, binds an approval to
the exact canonical set, enforces an approved baseline, and exposes a CI gate
with distinct exit codes. Neighbours exist (AppArmor complain-mode profiles,
`strace`, ReproZip, PEP 578 hooks, VSBox, CaMeL, FIDES, static capability
detectors). None of them was verified to combine all five. See
[docs/DECISION_LOG.md](docs/DECISION_LOG.md). No claim of absolute novelty is
made.

## Install

Python 3.10+, standard library only. No account, no API key, no daemon, no
root, no network.

```console
pip install -e .          # from a checkout
# or
python3 -m capdiff --version
```

## 60-second demo

```console
cd examples/demo && sh run_demo.sh
```

That script records a benign program, records an "upgraded" one with three new
powers, diffs them, writes an HTML report and an SVG badge, approves the benign
baseline, and shows an enforced run refusing a credential-file read.

## Commands

| Command | What it does | Exit on problem |
|---|---|---|
| `record LABEL -- CMD` | Observe one run, seal a receipt under `.capdiff/` | 1 runner/error |
| `show LABEL [--json]` | Print one receipt | 2 usage |
| `diff OLD NEW [--html F] [--badge F] [--json]` | Capability delta + reports | 3 escalation |
| `approve LABEL [--yes] [--actor A]` | Sign one exact capability set | 6 low confidence |
| `run --baseline LABEL -- CMD` | Enforce an approved baseline | 4 denied, 3 escalation, 5 ledger |
| `gate --baseline B --candidate C` | CI gate | 3 unapproved escalation, 5 ledger, 6 confidence |
| `report --format html\|svg\|json --out F OLD NEW` | Shareable artifact | 0 |
| `verify [--allow-empty]` | Verify chain, sealed head, and every receipt | 5 ledger |

Exit codes: `0` ok, `1` error, `2` usage, `3` capability escalation, `4`
denied before execution, `5` ledger/artifact failure, `6` confidence refusal.

## CI

```yaml
- name: capdiff gate
  run: |
    capdiff verify
    capdiff record candidate -- python3 your_app.py
    capdiff gate --baseline baseline --candidate candidate
```

Store the ledger head printed by `capdiff verify` as a CI secret or artifact.
The hash chain detects modification of retained records, but it cannot detect
truncation of its own tail without that external anchor. See
[SECURITY.md](SECURITY.md#ledger-limits).

## What a receipt contains

A receipt is canonical JSON: sorted capability tokens, a SHA-256 digest of the
whole set, event counts, confidence, notes, and evidence classes. Capability
tokens look like:

```
file:read:$ROOT/examples/demo/input.txt
file:write:$ROOT/examples/demo/output.txt
net:dns:example.com:443
net:connect:api.example:443
proc:exec:sh
import:requests
env:exposure:392e2b11e2a7493e
```

Environment **values** are never written. Even names are kept out of receipts:
only an opaque digest goes into the public artifact, so adding or removing one
variable invalidates the approval without leaking the host's environment layout.
Exact names live in a private `0600` sidecar inside `.capdiff/` (gitignored)
and are used only to scrub the child environment during enforcement.

Subprocess argv is hashed, never stored verbatim, because command lines carry
secrets. Paths are normalized to `$ROOT`, `$HOME`, `$ABS` tokens and control
characters are escaped, so two runs on different machines can be compared and
no untrusted string can inject a line into a report.

## Approvals

An approval is bound to `sha256(canonical_json(capability_set))` plus the
schema and normalizer versions. Change one capability, change the normalizer,
or change the native-code policy, and the old approval no longer matches.

`capdiff approve` prints every capability it is about to sign and requires an
interactive `approve` confirmation. `--yes` exists for scripted pipelines and
is recorded in the ledger as `non_interactive` with `actor_claimed: true`. It
is a claim made by the calling process, not proof that a human reviewed
anything. Do not let an agent pass it.

## Honest limits

- CPython audit events only. Native extensions, `ctypes`, C libraries,
  non-Python children, and anything before the hook is installed are outside
  the observation boundary.
- A single observed run is a sample, not a proof of all reachable behavior. A
  clean diff does not mean the program has no other capabilities.
- The in-process hook can abort documented pre-action events. It is not a
  kernel reference monitor. CPython's own documentation says Python-level
  audit hooks are not suitable for sandboxing.
- The local ledger is tamper-evident, not tamper-proof. A process running as
  the same user can rewrite both the chain and its anchor.
- `capdiff` does not detect prompt injection. It detects the *effect* of an
  injected action on auditable capabilities.

## About the 105k-star target

We did not treat 105,000 GitHub stars as an engineering KPI. Public data from
November 2026 shows that focused CLI tools such as `fzf` (~84k) and `ripgrep`
(~70k) sit below that threshold, while six-figure repositories are usually
learning resources, model releases, or platform-backed agents. Stars measure
attention, not usage. The plan optimises for time-to-first-result, a
copy-paste install, a shareable report, a CI gate, and honest documentation.
Those are controllable. A star count is not. See
[docs/DECISION_LOG.md](docs/DECISION_LOG.md#star-target-honesty).

## Layout

```
capdiff/_base.py          constants, exceptions, canonical codec
capdiff/normalization.py  pure audit-event normalization (hook-safe)
capdiff/model.py          receipts, digests, severity, diffs
capdiff/ledger.py         persistence, hash chain, approvals
capdiff/render.py         text / HTML / SVG output
capdiff/core.py           compatibility facade, zero logic
capdiff/_runner.py        in-process observer + execution
capdiff/cli.py            argparse commands
docs/ARCHITECTURE.md      deletion test and the deepening pass
docs/REVIEW_LOG.md        ten review rounds, findings, fixes, evidence
tests/golden/             frozen v1 behavior, byte-for-byte
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Run `python3 -m unittest discover -s
tests` before opening a PR. The characterization suite must stay byte-identical
unless you deliberately bump `NORMALIZER_VERSION` and re-freeze with an
explicit migration note.

## License

MIT. See [LICENSE](LICENSE).
