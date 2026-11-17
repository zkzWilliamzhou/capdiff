"""One-time architecture pass: split the frozen v1 monolith into deep modules.

Run ONCE, after scripts/freeze_golden.py has locked behavior. Each module body
is copied VERBATIM from capdiff/core.py by slicing on exact markers, so no
function body can be accidentally rewritten. capdiff/core.py then becomes a
compatibility facade that re-exports every public name.

After running this, `python -m unittest discover -s tests` must still pass,
including tests/test_characterization.py which compares byte-for-byte against
tests/golden/. If it does not pass, the split changed behavior and is rejected.
"""
from __future__ import annotations

import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "capdiff", "core.py")

HEADERS = {
    "capdiff/_base.py": '''"""capdiff._base — constants, exceptions and canonical serialization.

Dependency root. Pure: no filesystem access and no imports of other capdiff
modules. Keeping it acyclic lets the audit-hook hot path stay import-free.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys

''',
    "capdiff/normalization.py": '''"""capdiff.normalization — pure lexical normalization of CPython audit events.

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

''',
    "capdiff/model.py": '''"""capdiff.model — receipts, digests, severity and diffs.

Pure domain logic: no I/O and no process state. A receipt is a value; the
ledger decides how it is stored.
"""
from __future__ import annotations

import platform
import time

from capdiff._base import (
    SCHEMA_VERSION, NORMALIZER_VERSION, MAX_CAPABILITIES,
    SECRET_ENV_RE, CREDENTIAL_PATH_RE, EVENT_CLASSES,
    canonical_json, sha256_text,
)

''',
    "capdiff/ledger.py": '''"""capdiff.ledger — artifact persistence and the hash-chained approval log.

Deep module: one append/read interface over an append-only JSONL chain. Every
filesystem effect in capdiff is localized here, which makes the invariants
testable without a child process.
"""
from __future__ import annotations

import contextlib
import json
import os
import tempfile
import time
from pathlib import Path

try:
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - Windows
    _fcntl = None

from capdiff._base import (
    SCHEMA_VERSION, NORMALIZER_VERSION, GENESIS, LedgerError, UsageError,
    canonical_json, sha256_text,
)
from capdiff.model import capability_digest

''',
    "capdiff/render.py": '''"""capdiff.render — text, HTML and SVG output contracts.

Deliberately shallow: pure string assembly, frozen byte-for-byte by
tests/golden/. No template engine and no third-party dependency.
"""
from __future__ import annotations

from capdiff._base import SCHEMA_VERSION

''',
}

FACADE = '''"""capdiff.core — compatibility facade (zero behavior change).

The v1 monolith lived here. The architecture pass moved each responsibility
behind a deeper module while keeping this import surface byte-compatible:

    capdiff._base          constants, exceptions, canonical codec
    capdiff.normalization  pure lexical audit-event normalization (hook-safe)
    capdiff.model          receipts, digests, severity, diffs
    capdiff.ledger         persistence, hash chain, approvals
    capdiff.render         text / HTML / SVG output

Every name that was importable from capdiff.core remains importable from the
same path with the same object identity. tests/test_characterization.py proves
that the pure outputs are byte-identical to the frozen v1 artifacts.

This module contains NO logic. Do not add any.
"""
from __future__ import annotations

from pathlib import Path  # re-exported for legacy callers (cli, _runner)

from capdiff._base import (
    SCHEMA_VERSION, NORMALIZER_VERSION, GENESIS, EVENT_BUDGET, MAX_CAPABILITIES,
    EXIT_OK, EXIT_ERROR, EXIT_USAGE, EXIT_ESCALATION, EXIT_DENIED,
    EXIT_LEDGER, EXIT_CONFIDENCE,
    SECRET_ENV_RE, CREDENTIAL_PATH_RE, NATIVE_SUFFIXES, NATIVE_MODULES,
    STDLIB, EVENT_CLASSES, DEV_NULL_PATHS, _OPAQUE_CAPS,
    CapabilityDenied, LedgerError, UsageError,
    canonical_json, sha256_text, short_hash, _escape_controls, _final_token,
)
from capdiff.normalization import (
    normalize_path, normalize_event, _safe_name, is_ignored_path,
    build_ignore_prefixes, _access_from_open,
)
from capdiff.model import (
    severity, SEVERITY_ORDER, capability_digest, build_receipt, diff_receipts,
)
from capdiff.ledger import (
    state_dir, ledger_path, receipts_dir, env_sidecar_path, atomic_write,
    record_hash, read_ledger, head_path, _ledger_lock, append_ledger,
    verify_head, find_approval, approval_is_valid, load_receipt, save_receipt,
    default_actor,
)
from capdiff.render import (
    BOUNDARY, render_text_diff, render_html_diff, render_badge, _html_escape,
)

__all__ = [
    "SCHEMA_VERSION", "NORMALIZER_VERSION", "GENESIS", "EVENT_BUDGET",
    "MAX_CAPABILITIES", "EXIT_OK", "EXIT_ERROR", "EXIT_USAGE",
    "EXIT_ESCALATION", "EXIT_DENIED", "EXIT_LEDGER", "EXIT_CONFIDENCE",
    "SECRET_ENV_RE", "CREDENTIAL_PATH_RE", "NATIVE_SUFFIXES", "NATIVE_MODULES",
    "STDLIB", "EVENT_CLASSES", "DEV_NULL_PATHS", "_OPAQUE_CAPS",
    "CapabilityDenied", "LedgerError", "UsageError", "Path",
    "canonical_json", "sha256_text", "short_hash", "_escape_controls",
    "_final_token", "normalize_path", "normalize_event", "_safe_name",
    "is_ignored_path", "build_ignore_prefixes", "_access_from_open",
    "severity", "SEVERITY_ORDER", "capability_digest", "build_receipt",
    "diff_receipts", "state_dir", "ledger_path", "receipts_dir",
    "env_sidecar_path", "atomic_write", "record_hash", "read_ledger",
    "head_path", "append_ledger", "verify_head", "find_approval",
    "approval_is_valid", "load_receipt", "save_receipt", "default_actor",
    "BOUNDARY", "render_text_diff", "render_html_diff", "render_badge",
    "_html_escape",
]
'''

SEGMENTS = [
    ("capdiff/_base.py", 'SCHEMA_VERSION = "capdiff/1"', "def normalize_path("),
    ("capdiff/normalization.py", "def normalize_path(", "def severity("),
    ("capdiff/model.py", "def severity(", "# Ledger: hash-chained"),
    ("capdiff/ledger.py", "def state_dir(", "# Rendering\n"),
    ("capdiff/render.py", "BOUNDARY = (", None),
]


def slice_between(text, start_marker, end_marker):
    start = text.index(start_marker)
    if end_marker is None:
        return text[start:]
    end = text.index(end_marker, start)
    body = text[start:end]
    lines = body.rstrip().splitlines()
    # Drop the decorative comment block that introduces the NEXT section.
    while lines and (
        not lines[-1].strip()
        or lines[-1].lstrip().startswith("# ---")
    ):
        lines.pop()
    return "\n".join(lines) + "\n"


def main():
    with open(SRC, "r", encoding="utf-8") as handle:
        text = handle.read()
    # Preserve the exact v1 monolith as evidence for the zero-change claim.
    ref_dir = os.path.join(ROOT, "docs", "reference")
    os.makedirs(ref_dir, exist_ok=True)
    with open(os.path.join(ref_dir, "core_v1_monolith.py.txt"), "w",
              encoding="utf-8") as handle:
        handle.write(text)

    for filename, start_marker, end_marker in SEGMENTS:
        body = slice_between(text, start_marker, end_marker)
        path = os.path.join(ROOT, filename)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(HEADERS[filename] + body.rstrip() + "\n")
        print("wrote %-28s %5d lines" % (filename, (HEADERS[filename] + body).count("\n")))

    with open(SRC, "w", encoding="utf-8") as handle:
        handle.write(FACADE)
    print("wrote capdiff/core.py (compatibility facade)")


if __name__ == "__main__":
    main()
