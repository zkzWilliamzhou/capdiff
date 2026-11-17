"""capdiff command line interface."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

from capdiff import __version__, core

LABEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")


def split_target(argv):
    if "--" in argv:
        i = argv.index("--")
        return argv[:i], argv[i + 1 :]
    return argv, []


def check_label(label):
    if not LABEL_RE.match(label):
        raise core.UsageError("invalid label %r (letters, digits, . _ - only, max 64)" % label)


def safe_root(value):
    """Resolve the project root and refuse a symlinked state directory.

    A pre-created symlink at .capdiff would let an untrusted co-tenant redirect
    capdiff's own artifacts. We do not try to solve the general TOCTOU problem;
    we simply refuse the ambiguous shape.
    """
    root = os.path.abspath(value)
    if not os.path.isdir(root):
        raise core.UsageError("--root is not a directory: %s" % root)
    state = core.state_dir(root)
    if state.is_symlink() or core.ledger_path(root).is_symlink():
        raise core.UsageError("refusing to operate on a symlinked .capdiff/ state directory")
    return root


def runner_invocation(root, mode, label, out, policy=None, allow_native=False, target=()):
    argv = [
        sys.executable, "-m", "capdiff._runner",
        "--mode", mode, "--label", label, "--root", root, "--out", out,
    ]
    if policy:
        argv += ["--policy", policy]
    if allow_native:
        argv += ["--allow-native"]
    argv += ["--"] + list(target)
    return argv


def warn_state_permissions(root):
    """Some filesystems ignore chmod. Never imply privacy we cannot deliver."""
    bad = core.insecure_state_files(root)
    if bad:
        sys.stderr.write(
            "capdiff: WARNING -- %d .capdiff/ state files are accessible to other "
            "users because this filesystem ignored chmod (example: %s). "
            "Move the project to a filesystem that honors file modes, or restrict "
            "the directory with OS-level controls.\n" % (len(bad), bad[0])
        )


def run_child(argv, root):
    try:
        completed = subprocess.run(argv, cwd=root, check=False)
        return completed.returncode
    except OSError as exc:
        sys.stderr.write("capdiff: could not start runner: %s\n" % exc)
        return core.EXIT_ERROR


def cmd_record(args):
    target = args.target
    check_label(args.label)
    if not target:
        raise core.UsageError("record requires a target command after '--'")
    root = safe_root(args.root)
    core.state_dir(root).mkdir(parents=True, exist_ok=True)
    out = core.Path(core.receipts_dir(root) / ("%s.json" % args.label))
    if out.is_file() and not args.force:
        try:
            previous = json.loads(out.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            previous = {}
        raise core.UsageError(
            "receipt %r is already sealed (digest %s). Refusing to overwrite a sealed "
            "receipt. Use a new label, or pass --force to supersede it explicitly."
            % (args.label, previous.get("capability_digest", "unknown"))
        )
    if out.is_file() and args.force:
        core.append_ledger(root, "supersedes", {
            "label": args.label,
            "reason": "operator passed --force",
        }, core.default_actor())
    rc = run_child(runner_invocation(root, "record", args.label, str(out), target=target), root)
    if rc != core.EXIT_OK:
        core.append_ledger(root, "receipt_failed", {
            "label": args.label, "runner_exit": rc,
        }, core.default_actor())
        return rc
    try:
        receipt = core.load_receipt(root, args.label)
    except (core.UsageError, core.LedgerError) as exc:
        sys.stderr.write("capdiff: %s\n" % exc)
        return core.EXIT_LEDGER
    core.append_ledger(root, "receipt", {
        "label": args.label,
        "capability_digest": receipt["capability_digest"],
        "confidence": receipt["confidence"],
        # Raw argv can carry secrets on the command line. Store only a digest.
        "command_digest": "sha256:" + core.sha256_text(
            core.canonical_json(receipt["command"])
        ),
    }, core.default_actor())
    warn_state_permissions(root)
    sys.stdout.write("capdiff: receipt %r sealed (%d capabilities, confidence=%s)\n"
                     % (args.label, len(receipt["capabilities"]), receipt["confidence"]))
    return core.EXIT_OK


def cmd_run(args):
    target = args.target
    check_label(args.baseline)
    if not target:
        raise core.UsageError("run requires a target command after '--'")
    root = safe_root(args.root)
    warn_state_permissions(root)
    baseline = core.load_receipt(root, args.baseline)
    approved_native = bool(baseline.get("policy", {}).get("allow_native", False))
    if args.allow_native and not approved_native:
        sys.stderr.write(
            "capdiff: --allow-native conflicts with the approved baseline "
            "(allow_native=false). Re-record and re-approve with --allow-native, "
            "or remove the flag.\n"
        )
        return core.EXIT_CONFIDENCE
    allow_unapproved = bool(args.allow_unapproved)
    if allow_unapproved and os.environ.get("CAPDIFF_ALLOW_UNAPPROVED") != "1":
        sys.stderr.write(
            "capdiff: --allow-unapproved also requires CAPDIFF_ALLOW_UNAPPROVED=1 "
            "so the bypass cannot be a silent flag in an agent's command line.\n"
        )
        return core.EXIT_USAGE
    if not core.approval_is_valid(root, baseline) and not allow_unapproved:
        sys.stderr.write(
            "capdiff: baseline %r has no valid approval. Run 'capdiff approve %s' first "
            "(or pass --allow-unapproved for experimentation).\n" % (args.baseline, args.baseline)
        )
        return core.EXIT_CONFIDENCE
    if allow_unapproved:
        core.append_ledger(root, "enforcement_unapproved", {
            "baseline": args.baseline,
        }, core.default_actor())
    env_path = core.env_sidecar_path(root, args.baseline)
    try:
        env_names = json.loads(env_path.read_text(encoding="utf-8"))["env_names"]
    except (OSError, ValueError, KeyError) as exc:
        sys.stderr.write(
            "capdiff: private env sidecar for %r is missing or unreadable (%s). "
            "Refusing to enforce an incomplete baseline.\n" % (args.baseline, exc)
        )
        return core.EXIT_LEDGER
    policy_path = core.state_dir(root) / "policies" / ("%s.json" % args.baseline)
    core.atomic_write(policy_path, core.canonical_json({
        "label": args.baseline,
        "capability_digest": baseline["capability_digest"],
        "capabilities": baseline["capabilities"],
        "env_names": env_names,
        # Single source of truth: the approved receipt's policy, not argv.
        "allow_native": approved_native,
    }) + "\n")
    out = str(core.receipts_dir(root) / ("%s.enforce.json" % args.baseline))
    rc = run_child(runner_invocation(
        root, "enforce", args.baseline + ".enforce", out,
        policy=str(policy_path),
        allow_native=approved_native,
        target=target,
    ), root)
    if not core.Path(out).is_file():
        core.append_ledger(root, "enforcement_failed", {
            "baseline": args.baseline, "runner_exit": rc,
            "reason": "runner produced no receipt",
        }, core.default_actor())
        sys.stderr.write(
            "capdiff: runner produced no receipt (exit %d); the run is UNVERIFIED.\n" % rc
        )
        return core.EXIT_LEDGER
    try:
        observed = json.loads(core.Path(out).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        sys.stderr.write("capdiff: enforcement receipt unreadable: %s\n" % exc)
        return core.EXIT_LEDGER
    core.append_ledger(root, "enforcement", {
        "label": observed["label"],
        "baseline": args.baseline,
        "capability_digest": observed["capability_digest"],
        "denied": observed.get("error"),
        "runner_exit": rc,
    }, core.default_actor())
    # Post-run comparison is the primary gate. In-hook denial is only an
    # additional stop: some events are post-action or unobservable.
    denied = rc == core.EXIT_DENIED or (observed.get("error") or "").startswith("capability denied")
    if denied:
        sys.stderr.write("capdiff: an unapproved auditable operation was refused before execution.\n")
        return core.EXIT_DENIED
    extra = sorted(set(observed["capabilities"]) - set(baseline["capabilities"]))
    if extra:
        sys.stderr.write("capdiff: %d new capabilities observed during enforced run:\n" % len(extra))
        for cap in extra[:20]:
            sys.stderr.write("  + %s\n" % cap)
        return core.EXIT_ESCALATION
    if observed["confidence"] != "high" and not approved_native:
        sys.stderr.write("capdiff: confidence=%s; refusing to report a clean run.\n"
                         % observed["confidence"])
        return core.EXIT_CONFIDENCE
    sys.stdout.write("capdiff: enforced run matched approved baseline %r.\n" % args.baseline)
    return core.EXIT_OK


def cmd_show(args):
    check_label(args.label)
    root = safe_root(args.root)
    receipt = core.load_receipt(root, args.label)
    if args.json:
        sys.stdout.write(core.canonical_json(receipt) + "\n")
        return core.EXIT_OK
    sys.stdout.write("capdiff receipt %s  (confidence=%s, digest=%s)\n"
                     % (receipt["label"], receipt["confidence"], receipt["capability_digest"]))
    for cap in receipt["capabilities"]:
        sys.stdout.write("  %-7s %s\n" % (core.severity(cap), cap))
    for note in receipt["notes"]:
        sys.stdout.write("  note: %s\n" % note)
    sys.stdout.write("  " + core.BOUNDARY + "\n")
    return core.EXIT_OK


def load_pair(root, args):
    check_label(args.old)
    check_label(args.new)
    return core.load_receipt(root, args.old), core.load_receipt(root, args.new)


def cmd_diff(args):
    root = safe_root(args.root)
    old, new = load_pair(root, args)
    result = core.diff_receipts(old, new)
    if args.json:
        sys.stdout.write(core.canonical_json(result) + "\n")
    else:
        sys.stdout.write(core.render_text_diff(result) + "\n")
    if args.html:
        core.atomic_write(core.Path(args.html), core.render_html_diff(result),
                          mode=0o644, secure_parent=False)
        sys.stdout.write("capdiff: HTML report -> %s\n" % args.html)
    if args.badge:
        core.atomic_write(core.Path(args.badge), core.render_badge(result),
                          mode=0o644, secure_parent=False)
        sys.stdout.write("capdiff: SVG badge  -> %s\n" % args.badge)
    return core.EXIT_OK if not result["added"] else core.EXIT_ESCALATION


def cmd_approve(args):
    check_label(args.label)
    root = safe_root(args.root)
    receipt = core.load_receipt(root, args.label)
    allow_native = bool(args.allow_native or receipt.get("policy", {}).get("allow_native"))
    if receipt["confidence"] == "error":
        sys.stderr.write("capdiff: refusing to approve a receipt with confidence=error.\n")
        return core.EXIT_CONFIDENCE
    if receipt["native_code_detected"] and not allow_native:
        sys.stderr.write(
            "capdiff: native-code execution was observed. capdiff cannot confine native code.\n"
            "Confidence is low, and approval is denied unless --allow-native is explicitly set.\n"
        )
        return core.EXIT_CONFIDENCE
    if receipt["confidence"] != "high" and not args.threshold_low:
        sys.stderr.write(
            "capdiff: confidence=%s. Re-run with a clean observation, or pass "
            "--threshold-low to accept the risk explicitly.\n" % receipt["confidence"]
        )
        return core.EXIT_CONFIDENCE
    sys.stdout.write("capdiff: approval request for %r (digest %s)\n"
                     % (args.label, receipt["capability_digest"]))
    sys.stdout.write("  %d capabilities will be approved verbatim:\n" % len(receipt["capabilities"]))
    for cap in receipt["capabilities"]:
        sys.stdout.write("    %-7s %s\n" % (core.severity(cap), cap))
    for note in receipt["notes"]:
        sys.stdout.write("  note: %s\n" % note)
    sys.stdout.write("  " + core.BOUNDARY + "\n")
    if not args.yes:
        if not sys.stdin.isatty():
            sys.stderr.write("capdiff: approval requires an interactive terminal (or --yes).\n")
            return core.EXIT_USAGE
        try:
            answer = input("Type 'approve' to sign this exact capability set: ").strip()
        except (EOFError, KeyboardInterrupt):
            return core.EXIT_USAGE
        if answer != "approve":
            sys.stderr.write("capdiff: approval aborted.\n")
            return core.EXIT_USAGE
    else:
        # --yes is a claim made by the calling process, NOT authentication of a
        # human. Say so loudly, and record that fact in the ledger.
        sys.stderr.write(
            "capdiff: WARNING -- --yes is a non-interactive claim, not proof of "
            "human review. Do not let an agent pass this flag itself.\n"
        )
    actor = args.actor if args.actor is not None else core.default_actor()
    core.append_ledger(root, "approval", {
        "label": args.label,
        "schema_version": core.SCHEMA_VERSION,
        "normalizer_version": core.NORMALIZER_VERSION,
        "capability_digest": receipt["capability_digest"],
        "capabilities": receipt["capabilities"],
        "allow_native": allow_native,
        "confidence": receipt["confidence"],
        "actor_claimed": True,
        "non_interactive": bool(args.yes),
        "approval_origin": os.environ.get("CAPDIFF_APPROVAL_ORIGIN", "unspecified"),
    }, actor)
    sys.stdout.write("capdiff: approved by %s (claimed).\n" % actor)
    return core.EXIT_OK


def cmd_gate(args):
    check_label(args.baseline)
    check_label(args.candidate)
    root = safe_root(args.root)
    try:
        core.read_ledger(root)
    except core.LedgerError as exc:
        sys.stderr.write("capdiff: LEDGER FAILURE: %s\n" % exc)
        return core.EXIT_LEDGER
    baseline = core.load_receipt(root, args.baseline)
    candidate = core.load_receipt(root, args.candidate)
    result = core.diff_receipts(baseline, candidate)
    sys.stdout.write(core.render_text_diff(result) + "\n")
    if candidate["confidence"] == "error":
        sys.stderr.write("capdiff: candidate receipt has confidence=error.\n")
        return core.EXIT_CONFIDENCE
    if candidate["native_code_detected"] and not candidate.get("policy", {}).get("allow_native"):
        sys.stderr.write("capdiff: native code detected; refusing to pass gate.\n")
        return core.EXIT_CONFIDENCE
    if not result["added"]:
        sys.stdout.write("capdiff: PASS — no new auditable capabilities.\n")
        return core.EXIT_OK
    if core.find_approval(root, candidate["capability_digest"]) is not None:
        sys.stdout.write("capdiff: PASS — candidate capability set carries a valid approval.\n")
        return core.EXIT_OK
    sys.stderr.write("capdiff: FAIL — %d new capabilities, no matching approval.\n"
                     % len(result["added"]))
    return core.EXIT_ESCALATION


def cmd_report(args):
    root = safe_root(args.root)
    old, new = load_pair(root, args)
    result = core.diff_receipts(old, new)
    if args.format == "json":
        text = core.canonical_json(result) + "\n"
    elif args.format == "svg":
        text = core.render_badge(result) + "\n"
    else:
        text = core.render_html_diff(result)
    core.atomic_write(core.Path(args.out), text, mode=0o644, secure_parent=False)
    sys.stdout.write("capdiff: %s report -> %s\n" % (args.format, args.out))
    return core.EXIT_OK


def cmd_verify(args):
    root = safe_root(args.root)
    warn_state_permissions(root)
    try:
        records = core.read_ledger(root)
        anchor = core.verify_head(root, records)
    except core.LedgerError as exc:
        sys.stderr.write("capdiff: LEDGER FAILURE: %s\n" % exc)
        return core.EXIT_LEDGER
    except (OSError, ValueError) as exc:
        sys.stderr.write("capdiff: ledger anchor unreadable: %s\n" % exc)
        return core.EXIT_LEDGER
    if not records and not args.allow_empty:
        sys.stderr.write(
            "capdiff: no ledger records. A project with no recorded runs must not "
            "pass verification silently (use --allow-empty if this is intentional).\n"
        )
        return core.EXIT_LEDGER
    # Verify every receipt, not just the chain.
    bad = []
    receipts = core.receipts_dir(root)
    if receipts.is_dir():
        for path in sorted(receipts.glob("*.json")):
            try:
                core.load_receipt(root, path.stem)
            except (core.UsageError, core.LedgerError) as exc:
                bad.append("%s: %s" % (path.name, exc))
    if bad:
        for item in bad:
            sys.stderr.write("capdiff: BAD RECEIPT %s\n" % item)
        return core.EXIT_LEDGER
    counts = {}
    for record in records:
        counts[record["type"]] = counts.get(record["type"], 0) + 1
    sys.stdout.write("capdiff: ledger verified, %d records %s | %s\n"
                     % (len(records), json.dumps(counts, sort_keys=True), anchor))
    return core.EXIT_OK


def build_parser():
    parser = argparse.ArgumentParser(
        prog="capdiff",
        description="Capability diff and approval gate for auditable Python runtime behavior. NOT a sandbox.",
    )
    parser.add_argument("--version", action="version", version="capdiff " + __version__)
    parser.add_argument("--root", default=os.getcwd(), help="project root (default: cwd)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("record", help="observe one run and seal a receipt")
    p.add_argument("label")
    p.add_argument("--force", action="store_true",
                   help="supersede an existing sealed receipt (recorded in the ledger)")
    p.set_defaults(func=cmd_record)

    p = sub.add_parser("run", help="run a target against an approved baseline")
    p.add_argument("--baseline", required=True)
    p.add_argument("--allow-unapproved", action="store_true")
    p.add_argument("--allow-native", action="store_true")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("show", help="print one receipt")
    p.add_argument("label")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("diff", help="diff two receipts")
    p.add_argument("old")
    p.add_argument("new")
    p.add_argument("--json", action="store_true")
    p.add_argument("--html")
    p.add_argument("--badge")
    p.set_defaults(func=cmd_diff)

    p = sub.add_parser("approve", help="sign one exact capability set (human action)")
    p.add_argument("label")
    p.add_argument("--yes", action="store_true", help="non-interactive confirmation")
    p.add_argument("--actor")
    p.add_argument("--allow-native", action="store_true")
    p.add_argument("--threshold-low", action="store_true")
    p.set_defaults(func=cmd_approve)

    p = sub.add_parser("gate", help="CI gate: fail on unapproved capability escalation")
    p.add_argument("--baseline", default="baseline")
    p.add_argument("--candidate", default="candidate")
    p.set_defaults(func=cmd_gate)

    p = sub.add_parser("report", help="write a shareable html/svg/json report")
    p.add_argument("--format", choices=("html", "svg", "json"), default="html")
    p.add_argument("--out", required=True)
    p.add_argument("old")
    p.add_argument("new")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("verify", help="verify the hash-chained ledger and all receipts")
    p.add_argument("--allow-empty", action="store_true")
    p.set_defaults(func=cmd_verify)
    return parser


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    head, target = split_target(argv)
    parser = build_parser()
    try:
        args = parser.parse_args(head)
        args.target = target
        return args.func(args)
    except core.UsageError as exc:
        sys.stderr.write("capdiff: %s\n" % exc)
        return core.EXIT_USAGE
    except core.LedgerError as exc:
        sys.stderr.write("capdiff: LEDGER FAILURE: %s\n" % exc)
        return core.EXIT_LEDGER
    except FileNotFoundError as exc:
        sys.stderr.write("capdiff: missing file: %s\n" % exc)
        return core.EXIT_ERROR
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
