"""capdiff.normalization — pure lexical normalization of CPython audit events.

Deep module: one interface (`normalize_event`) over a small explicit context.
It performs no I/O, calls no untrusted dunder, and imports no ledger, receipt
or rendering code. This is the only capdiff module allowed to execute inside
the audit hook.
"""
from __future__ import annotations

import os
import sys
import unicodedata
from pathlib import Path

from capdiff._base import (
    NATIVE_SUFFIXES, NATIVE_MODULES, STDLIB, EVENT_CLASSES, DEV_NULL_PATHS,
    _OPAQUE_CAPS, _escape_controls, _final_token, canonical_json,
    sha256_text, short_hash,
)

def normalize_path(value, root: str, home: str):
    """Purely lexical normalization. No filesystem access (hook-safe).

    Returns a portable token: $ROOT/..., $HOME/..., or $ABS/...
    Returns None for shapes we must not guess at (integer file descriptors,
    unknown objects) so the caller records an opaque fallback instead.
    """
    if isinstance(value, bool) or isinstance(value, int):
        return None
    if isinstance(value, bytes):
        try:
            value = os.fsdecode(value)
        except Exception:
            return None
    elif isinstance(value, str):
        pass
    elif isinstance(value, Path) and type(value).__module__.startswith("pathlib"):
        # pathlib is stdlib and safe. Any OTHER os.PathLike would require
        # calling __fspath__ on an untrusted object, which can run arbitrary
        # code and re-enter the audit hook. Refuse instead.
        value = str(value)
    else:
        return None
    value = unicodedata.normalize("NFC", value)
    if not value:
        return None
    path = value if os.path.isabs(value) else os.path.join(root, value)
    path = os.path.normpath(path).replace(os.sep, "/")
    root_s = str(root).replace(os.sep, "/").rstrip("/")
    home_s = str(home).replace(os.sep, "/").rstrip("/")
    if path == root_s:
        return "$ROOT"
    if root_s and path.startswith(root_s + "/"):
        return _final_token("$ROOT/" + path[len(root_s) + 1 :])
    if path == home_s:
        return "$HOME"
    if home_s and path.startswith(home_s + "/"):
        return _final_token("$HOME/" + path[len(home_s) + 1 :])
    return _final_token("$ABS/" + path.lstrip("/"))


def _safe_name(value, default: str = "unknown") -> str:
    """Never call str()/repr() on untrusted objects inside the audit hook."""
    if isinstance(value, str):
        return _escape_controls(value[:200])
    if isinstance(value, bytes):
        try:
            return _escape_controls(os.fsdecode(value)[:200])
        except Exception:
            return default
    return default


def is_ignored_path(path: str, ignore_prefixes) -> bool:
    for prefix in ignore_prefixes:
        if path == prefix or path.startswith(prefix.rstrip("/") + "/"):
            return True
    low = path.lower()
    if low.endswith(".pyc") or "/__pycache__/" in low or low.endswith("/__pycache__"):
        return True
    return path in DEV_NULL_PATHS


def build_ignore_prefixes(root: str, package_dir: str, extra=()) -> tuple:
    prefixes = set()
    for candidate in (
        getattr(sys, "prefix", ""),
        getattr(sys, "base_prefix", ""),
        getattr(sys, "exec_prefix", ""),
        package_dir,
        os.path.join(root, ".capdiff"),
        "/proc",
        "/sys",
    ):
        if candidate:
            prefixes.add(os.path.normpath(str(candidate)).replace(os.sep, "/").rstrip("/"))
    for item in extra:
        if item:
            prefixes.add(os.path.normpath(str(item)).replace(os.sep, "/").rstrip("/"))
    return tuple(sorted(prefixes))


def _access_from_open(mode, flags) -> str:
    if isinstance(flags, int):
        write_bits = (
            getattr(os, "O_WRONLY", 1)
            | getattr(os, "O_RDWR", 2)
            | getattr(os, "O_CREAT", 64)
            | getattr(os, "O_APPEND", 1024)
            | getattr(os, "O_TRUNC", 512)
        )
        if flags & write_bits:
            return "write"
        return "read"
    mode_text = _safe_name(mode, "r")
    if any(ch in mode_text for ch in "wax+"):
        return "write"
    return "read"


def normalize_event(event, args, ctx):
    """Map one CPython audit event to zero or more canonical capabilities.

    Returns (caps, timing, native_flag, note). This function is called from the
    audit hook: it must be allocation-light, must not touch the filesystem, and
    must never raise. Every branch is defensive about argument shape.
    """
    timing = EVENT_CLASSES.get(event)
    if timing is None:
        return [], None, False, ""
    root = ctx["root"]
    home = ctx["home"]
    ignore = ctx["ignore"]
    caps = []
    native = False
    note = ""

    try:
        if event == "open":
            raw = args[0] if len(args) > 0 else None
            mode = args[1] if len(args) > 1 else "r"
            flags = args[2] if len(args) > 2 else None
            # The literal, un-normalized absolute form is used for ignore checks.
            literal = _safe_name(raw, "")
            if not literal:
                return ["file:unknown:fd-or-opaque"], timing, False, "opaque open() argument"
            abs_literal = (
                literal
                if os.path.isabs(literal)
                else os.path.normpath(os.path.join(root, literal))
            ).replace(os.sep, "/")
            if is_ignored_path(abs_literal, ignore):
                return [], timing, False, ""
            token = normalize_path(raw, root, home)
            if token is None:
                return ["file:unknown:fd-or-opaque"], timing, False, "unresolvable path"
            caps.append("file:%s:%s" % (_access_from_open(mode, flags), token))

        elif event in ("socket.connect",):
            addr = args[1] if len(args) > 1 else None
            if isinstance(addr, tuple) and len(addr) >= 2:
                host = _safe_name(addr[0], "unknown-host")
                port = addr[1] if isinstance(addr[1], int) else _safe_name(addr[1], "0")
                caps.append("net:connect:%s:%s" % (host, port))
            elif isinstance(addr, str):
                caps.append("net:connect:unix:%s" % normalize_path(addr, root, home))
            else:
                caps.append("net:connect:unknown:%s" % type(addr).__name__)
                note = "non-standard socket address shape"

        elif event == "socket.getaddrinfo":
            host = _safe_name(args[0] if len(args) > 0 else None, "unknown-host")
            port = args[1] if len(args) > 1 and isinstance(args[1], int) else 0
            caps.append("net:dns:%s:%s" % (host, port))
            if len(host) > 120 or host.count(".") > 6:
                note = "long/high-label DNS name; possible tunneling"

        elif event == "subprocess.Popen":
            executable = args[0] if len(args) > 0 else None
            argv = args[1] if len(args) > 1 else None
            name = _safe_name(executable, "")
            if not name and isinstance(argv, (list, tuple)) and argv:
                name = _safe_name(argv[0], "")
            if not name and isinstance(argv, str):
                # Must go through _safe_name: argv is untrusted and can carry
                # control characters that would inject lines into reports.
                name = _safe_name(argv.split(" ", 1)[0], "")
            base = os.path.basename(name.replace(os.sep, "/")) or "unknown"
            caps.append("proc:exec:%s" % base)
            # Exact argv is deliberately NOT stored: it may contain secrets.
            caps.append("proc:argv:%s" % short_hash(argv))
            if isinstance(argv, str):
                caps.append("proc:shell:string-form")

        elif event == "os.system":
            command = args[0] if len(args) > 0 else ""
            caps.append("proc:shell:%s" % short_hash(command))

        elif event == "ctypes.dlopen":
            native = True
            caps.append("native:dlopen:%s" % short_hash(args[0] if args else None))

        elif event == "import":
            module = _safe_name(args[0] if len(args) > 0 else None, "")
            filename = args[1] if len(args) > 1 else None
            top = module.split(".")[0] if module else ""
            if not top or top == "capdiff":
                return [], timing, False, ""
            # ctypes IS in the stdlib, so this check must come BEFORE the
            # stdlib-noise filter. Otherwise the most important native escape
            # hatch is silently discarded.
            if top in NATIVE_MODULES:
                native = True
                caps.append("native:import:%s" % top)
                note = "arbitrary native execution module imported"
            elif top in STDLIB or top.startswith("_"):
                return [], timing, False, ""
            elif isinstance(filename, str) and filename.lower().endswith(NATIVE_SUFFIXES):
                native = True
                caps.append("native:import:%s" % top)
                note = "native extension module imported"
            caps.append("import:%s" % top)

        elif event in (
            "os.remove", "os.rename", "os.mkdir", "os.rmdir",
            "os.listdir", "os.scandir", "os.chmod", "os.stat",
        ):
            verb = event.split(".", 1)[1]
            raw = args[0] if len(args) > 0 else None
            literal = _safe_name(raw, "")
            if not literal:
                return ["fs:unknown:%s" % verb], timing, False, "opaque fs argument"
            abs_literal = (
                literal
                if os.path.isabs(literal)
                else os.path.normpath(os.path.join(root, literal))
            ).replace(os.sep, "/")
            if is_ignored_path(abs_literal, ignore):
                return [], timing, False, ""
            token = normalize_path(raw, root, home)
            if token is None:
                return ["fs:unknown:%s" % verb], timing, False, "unresolvable path"
            if event == "os.rename" and len(args) > 1:
                dst = normalize_path(args[1], root, home)
                caps.append("fs:rename:%s->%s" % (token, dst or "$UNKNOWN"))
            else:
                caps.append("fs:%s:%s" % (verb, token))

        elif event in ("exec", "compile"):
            return [], timing, False, ""
    except Exception:
        # A hook that raises is worse than an imprecise record. Use a
        # preallocated tuple so the error path cannot allocate under pressure.
        return list(_OPAQUE_CAPS), timing, False, "normalizer raised; recorded opaquely"

    return caps, timing, native, note
