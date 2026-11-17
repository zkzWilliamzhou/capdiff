"""capdiff.core — compatibility facade (zero behavior change).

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
    default_actor, insecure_state_files,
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
    "insecure_state_files",
    "BOUNDARY", "render_text_diff", "render_html_diff", "render_badge",
    "_html_escape",
]
