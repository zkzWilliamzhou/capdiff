"""capdiff in-process runner.

Launched as: python -m capdiff._runner --mode record|enforce ... -- script.py [args]

It installs a CPython audit hook BEFORE executing the target, pre-warms every
module the hook needs (so the hook never triggers an import), confirms the hook
is actually installed, runs the target via runpy, then writes a receipt with the
hook deactivated.

Nothing in this file claims to sandbox the target. See SECURITY.md.
"""
from __future__ import annotations

import json
import os
import runpy
import sys
import time
import unicodedata  # noqa: F401  (pre-warmed for the hook)
import hashlib      # noqa: F401
import platform     # noqa: F401

# Imports must happen BEFORE the hook is installed: the hook never performs
# an import, a filesystem call, or a str()/repr() on an untrusted object.
from capdiff import core


class Observer:
    def __init__(self, ctx, mode="record", policy=None, allow_native=False):
        self.ctx = ctx
        self.mode = mode
        self.policy = frozenset(policy or ())
        self.allow_native = allow_native
        self.active = True
        self.boot_confirmed = False
        self.caps = set()
        self.event_counts = {}
        self.suppressed = 0
        self.budget_exceeded = False
        self.native_detected = False
        self.notes = []
        self.denied = None
        self.total = 0

    def hook(self, event, args):
        if not self.active:
            return
        if event == "capdiff.boot":
            self.boot_confirmed = True
            return
        self.total += 1
        if self.total > core.EVENT_BUDGET:
            self.budget_exceeded = True
            return
        if event not in core.EVENT_CLASSES:
            self.suppressed += 1
            return
        self.event_counts[event] = self.event_counts.get(event, 0) + 1
        caps, timing, native, note = core.normalize_event(event, args, self.ctx)
        if note and note not in self.notes:
            self.notes.append(note)
        if native:
            self.native_detected = True
        for cap in caps:
            if len(self.caps) < core.MAX_CAPABILITIES:
                self.caps.add(cap)
            else:
                self.budget_exceeded = True
        # Only documented pre-action events may be denied. Post-action events
        # are observations and must never be presented as prevention.
        if self.mode == "enforce" and timing == "pre":
            for cap in caps:
                if cap not in self.policy:
                    self.denied = cap
                    raise core.CapabilityDenied(
                        "capdiff: capability not in approved baseline: %s" % cap
                    )


def parse_args(argv):
    try:
        marker = argv.index("--")
    except ValueError:
        raise core.UsageError("runner requires '--' before the target command")
    head, command = argv[:marker], argv[marker + 1 :]
    opts = {"mode": "record", "label": "run", "root": os.getcwd(), "out": None,
            "policy": None, "allow-native": False}
    i = 0
    while i < len(head):
        key = head[i]
        if key in ("--mode", "--label", "--root", "--out", "--policy"):
            if i + 1 >= len(head):
                raise core.UsageError("missing value for %s" % key)
            opts[key[2:]] = head[i + 1]
            i += 2
        elif key == "--allow-native":
            opts["allow-native"] = True
            i += 1
        else:
            raise core.UsageError("unknown runner option %r" % key)
    if not command:
        raise core.UsageError("no target command after '--'")
    # `capdiff record L -- python3 app.py` is the documented form. The runner
    # IS the interpreter, so drop a leading interpreter token and interpreter
    # flags rather than trying to runpy the word "python3".
    first = os.path.basename(command[0])
    if first == os.path.basename(sys.executable) or first.startswith("python"):
        command = command[1:]
        while command and command[0].startswith("-") and len(command[0]) <= 3:
            command = command[1:]
    if not command:
        raise core.UsageError("no target script after the interpreter token")
    if not opts["out"]:
        raise core.UsageError("runner requires --out")
    return opts, command


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        opts, command = parse_args(argv)
    except core.UsageError as exc:
        sys.stderr.write("capdiff runner: %s\n" % exc)
        return core.EXIT_USAGE

    root = os.path.abspath(opts["root"])
    home = os.path.abspath(os.path.expanduser("~"))
    script = command[0]
    script_path = os.path.abspath(os.path.join(root, script)) if not os.path.isabs(script) else script
    package_dir = os.path.dirname(os.path.abspath(core.__file__))

    # Only the script file itself is interpreter noise. Ignoring its whole
    # directory would silently hide every file the target actually touches.
    ignore = core.build_ignore_prefixes(root, package_dir, extra=(script_path,))
    ctx = {"root": root, "home": home, "ignore": ignore}

    policy = None
    if opts["mode"] == "enforce":
        if not opts["policy"]:
            raise core.UsageError("enforce mode requires --policy")
        try:
            with open(opts["policy"], "r", encoding="utf-8") as handle:
                policy_doc = json.load(handle)
        except (OSError, ValueError) as exc:
            sys.stderr.write("capdiff: cannot load baseline policy: %s\n" % exc)
            return core.EXIT_LEDGER
        policy = set(policy_doc["capabilities"])
        # Environment scrubbing is a real, process-level control: the target
        # cannot see env names that were not in the approved baseline. This is
        # the one control that also holds against native code.
        allowed_env = set(policy_doc.get("env_names", []))
        if not allowed_env:
            sys.stderr.write("capdiff: baseline policy has no env allowlist; refusing to enforce.\n")
            return core.EXIT_LEDGER
        for name in list(os.environ.keys()):
            if name not in allowed_env:
                os.environ.pop(name, None)

    env_names = sorted(os.environ.keys())
    # Exact names live only in a private 0600 sidecar inside .capdiff/, which
    # is gitignored. The public receipt carries only an opaque digest.
    core.atomic_write(
        core.env_sidecar_path(root, opts["label"]),
        core.canonical_json({"label": opts["label"], "env_names": env_names}) + "\n",
    )
    observer = Observer(ctx, mode=opts["mode"], policy=policy,
                        allow_native=bool(opts["allow-native"]))

    # hook installation + confirmation. If an earlier hook suppresses ours,
    # boot_confirmed stays False and we refuse to produce a clean verdict.
    sys.addaudithook(observer.hook)
    try:
        sys.audit("capdiff.boot")
    except Exception:
        pass
    boot_ok = observer.boot_confirmed

    error = None
    exit_code = core.EXIT_OK
    sys.argv = [script_path] + list(command[1:])
    sys.path.insert(0, os.path.dirname(script_path))
    try:
        runpy.run_path(script_path, run_name="__main__")
    except core.CapabilityDenied as exc:
        error = "capability denied: %s" % exc
        exit_code = core.EXIT_DENIED
    except SystemExit as exc:
        code = exc.code
        if code not in (None, 0):
            error = "target exited with status %r" % (code,)
            exit_code = core.EXIT_ERROR
    except BaseException as exc:
        # Never repr()/str() a hostile exception object into our artifacts.
        error = "target raised %s" % type(exc).__name__
        exit_code = core.EXIT_ERROR
    finally:
        observer.active = False

    # A target may catch PermissionError and continue. The denial still
    # happened at the hook, so it must be reported regardless of the target's
    # own exception handling.
    if observer.denied and exit_code == core.EXIT_OK:
        error = "capability denied: capdiff: capability not in approved baseline: %s" % observer.denied
        exit_code = core.EXIT_DENIED
    if not boot_ok:
        error = (error + "; " if error else "") + "hook installation could not be confirmed"
        exit_code = core.EXIT_ERROR
    if observer.native_detected and not observer.allow_native:
        observer.notes.append(
            "native-code execution was observed. capdiff cannot confine native code. "
            "Confidence is low, and approval is denied unless allow_native=true is "
            "explicitly set in a reviewed baseline."
        )
    if observer.budget_exceeded:
        observer.notes.append("observation budget exceeded; receipt is incomplete")

    receipt = core.build_receipt(
        label=opts["label"],
        command=command,
        capabilities=observer.caps,
        env_names=env_names,
        event_counts=observer.event_counts,
        suppressed=observer.suppressed,
        budget_exceeded=observer.budget_exceeded,
        native_detected=observer.native_detected,
        notes=observer.notes,
        ignore_prefixes=ignore,
        allow_native=bool(opts["allow-native"]),
        error=error,
    )
    core.atomic_write(core.Path(opts["out"]), core.canonical_json(receipt) + "\n")

    sys.stdout.write(
        "capdiff: %s %d capabilities (confidence=%s, native=%s, denied=%s)\n"
        % (opts["mode"], len(receipt["capabilities"]), receipt["confidence"],
           receipt["native_code_detected"], observer.denied or "none")
    )
    if error:
        sys.stderr.write("capdiff: %s\n" % error)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
