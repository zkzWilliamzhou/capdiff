"""capdiff._base — constants, exceptions and canonical serialization.

Dependency root. Pure: no filesystem access and no imports of other capdiff
modules. Keeping it acyclic lets the audit-hook hot path stay import-free.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys

SCHEMA_VERSION = "capdiff/1"
NORMALIZER_VERSION = "1.0.0"
GENESIS = "0" * 64
EVENT_BUDGET = 200_000
MAX_CAPABILITIES = 5_000

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_USAGE = 2
EXIT_ESCALATION = 3
EXIT_DENIED = 4
EXIT_LEDGER = 5
EXIT_CONFIDENCE = 6

SECRET_ENV_RE = re.compile(
    r"(SECRET|TOKEN|PASSWORD|PASSWD|PRIVATE_KEY|PRIVATE|CREDENTIAL|API_KEY|ACCESS_KEY|SESSION_KEY)",
    re.IGNORECASE,
)
CREDENTIAL_PATH_RE = re.compile(
    r"(^|[/_.-])(\.ssh|\.aws|\.gnupg|id_rsa|id_ed25519|credentials|private_key|\.env|secret|token|keychain|shadow|passwd)([/_.-]|$)",
    re.IGNORECASE,
)
NATIVE_SUFFIXES = (".so", ".pyd", ".dylib", ".dll")
NATIVE_MODULES = frozenset({"ctypes", "_ctypes", "cffi", "cffi_backend", "dlopen"})
STDLIB = frozenset(getattr(sys, "stdlib_module_names", ()))

# "pre"  -> CPython raises the event before the operation; a hook exception
#          aborts it. These are the ONLY events allowed into fail-closed policy.
# "post" -> observation only. Never used to claim prevention.
EVENT_CLASSES = {
    "open": "pre",
    "os.remove": "pre",
    "os.rename": "pre",
    "os.mkdir": "pre",
    "os.rmdir": "pre",
    "os.listdir": "pre",
    "os.scandir": "pre",
    "os.chmod": "pre",
    "os.stat": "post",
    "subprocess.Popen": "pre",
    "os.system": "pre",
    "socket.connect": "pre",
    "socket.getaddrinfo": "pre",
    "import": "pre",
    "ctypes.dlopen": "pre",
    "exec": "post",
    "compile": "post",
}

# Paths that are pure interpreter / capdiff noise. Kept explicit and versioned:
# the digest of this list is part of every approval, so changing normalization
# rules invalidates old approvals.
DEV_NULL_PATHS = frozenset({"/dev/null", "/dev/urandom", "/dev/random", "/dev/zero"})
_OPAQUE_CAPS = ("unknown:opaque",)


class CapabilityDenied(PermissionError):
    """Raised from the audit hook before an unapproved pre-action operation."""


class LedgerError(Exception):
    """The ledger is missing, malformed, reordered, or cryptographically broken."""


class UsageError(Exception):
    """Invalid CLI use."""


def canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_text(value) -> str:
    if isinstance(value, str):
        value = value.encode("utf-8")
    return hashlib.sha256(value).hexdigest()


def short_hash(value) -> str:
    return sha256_text(canonical_json(value))[:16]


def _escape_controls(text: str) -> str:
    """Losslessly escape control characters in untrusted path/host data.

    A capability token must be a single canonical line. A path containing \n,
    \r, \t or NUL would otherwise inject lines into text reports, HTML, and the
    ledger. The marker '~' is escaped too, so the mapping is bijective and two
    distinct paths can never collapse onto the same token.
    """
    out = []
    for ch in text:
        code = ord(ch)
        if ch == "~":
            out.append("~007E")
        elif code < 32 or code == 127:
            out.append("~%04X" % code)
        else:
            out.append(ch)
    return "".join(out)


def _final_token(text: str) -> str:
    """Bound token length while keeping the semantic prefix and uniqueness."""
    escaped = _escape_controls(text)
    if len(escaped) <= 512:
        return escaped
    return escaped[:80] + "~LONG~" + sha256_text(text)[:32]
