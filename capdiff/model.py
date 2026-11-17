"""capdiff.model — receipts, digests, severity and diffs.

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

def severity(cap: str) -> str:
    if cap.startswith(("native:", "net:", "proc:", "unknown:")):
        return "high"
    if cap.startswith("fs:") and cap.split(":", 2)[1] in ("chmod", "remove", "rename"):
        return "high"
    if cap.startswith("file:write:") and not cap.startswith("file:write:$ROOT"):
        return "high"
    if cap.startswith("file:") or cap.startswith("fs:"):
        if CREDENTIAL_PATH_RE.search(cap):
            return "high"
        if "$ABS" in cap or "$HOME" in cap:
            return "medium"
        return "low"
    if cap.startswith("env:"):
        return "high" if SECRET_ENV_RE.search(cap) else "low"
    if cap.startswith("import:"):
        return "medium"
    return "low"


SEVERITY_ORDER = {"info": 0, "low": 1, "medium": 2, "high": 3}


def capability_digest(capabilities, allow_native=False, symlink_policy="lexical-only",
                      dns_policy="separate", normalizer_version=NORMALIZER_VERSION) -> str:
    payload = {
        "schema_version": SCHEMA_VERSION,
        "normalizer_version": normalizer_version,
        "capabilities": sorted(set(capabilities)),
        "allow_native": bool(allow_native),
        "symlink_policy": symlink_policy,
        "dns_policy": dns_policy,
    }
    return "sha256:" + sha256_text(canonical_json(payload))


def build_receipt(label, command, capabilities, env_names, event_counts, suppressed,
                  budget_exceeded, native_detected, notes, ignore_prefixes,
                  interpreter=None, allow_native=False, error=None) -> dict:
    caps = sorted(set(capabilities))
    if len(caps) > MAX_CAPABILITIES:
        notes = list(notes) + ["capability cap reached; receipt is incomplete"]
        caps = caps[:MAX_CAPABILITIES]
        budget_exceeded = True
    # Environment VALUES are never stored. Even names can be sensitive, and a
    # full name list turns a receipt into an inventory of the host. We store one
    # opaque digest instead: any added/removed var changes the capability set,
    # so approvals still invalidate on drift without leaking names.
    env_snapshot = sorted(set(env_names))
    env_names_hash = sha256_text(canonical_json(env_snapshot))
    caps = sorted(set(caps + ["env:exposure:%s" % env_names_hash[:16]]))
    confidence = "error" if error else "high"
    if native_detected or budget_exceeded:
        confidence = "low"
    if not error and not native_detected and not budget_exceeded:
        for cap in caps:
            if cap.startswith(("unknown:", "file:unknown", "fs:unknown", "net:connect:unknown")):
                confidence = "medium"
                break
    receipt = {
        "schema_version": SCHEMA_VERSION,
        "normalizer_version": NORMALIZER_VERSION,
        "label": label,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "interpreter": interpreter or platform.python_version(),
        "platform": platform.platform(),
        "command": list(command),
        "capabilities": caps,
        "capability_digest": capability_digest(caps, allow_native=allow_native),
        "env_name_count": len(env_snapshot),
        "env_names_hash": "sha256:" + env_names_hash,
        "event_counts": dict(sorted(event_counts.items())),
        "suppressed_events": suppressed,
        "observation_budget_exceeded": bool(budget_exceeded),
        "native_code_detected": bool(native_detected),
        "confidence": confidence,
        "notes": list(dict.fromkeys(n for n in notes if n)),
        "error": error,
        "policy": {
            "allow_native": bool(allow_native),
            "symlink_policy": "lexical-only",
            "dns_policy": "separate",
            "ignore_digest": "sha256:" + sha256_text(canonical_json(list(ignore_prefixes))),
        },
        "evidence_classes": {
            "pre_action": sorted(k for k, v in EVENT_CLASSES.items() if v == "pre"),
            "post_action": sorted(k for k, v in EVENT_CLASSES.items() if v == "post"),
        },
    }
    return receipt


def diff_receipts(old: dict, new: dict) -> dict:
    o = set(old.get("capabilities", []))
    n = set(new.get("capabilities", []))
    added = sorted(n - o)
    removed = sorted(o - n)
    grouped = {"high": [], "medium": [], "low": [], "info": []}
    for cap in added:
        grouped[severity(cap)].append(cap)
    top = max(
        (sev for sev, items in grouped.items() if items),
        key=lambda s: SEVERITY_ORDER[s],
        default="info",
    )
    notes = []
    for key in ("normalizer_version", "schema_version"):
        if old.get(key) != new.get(key):
            notes.append("%s differs between receipts (%s -> %s)" %
                         (key, old.get(key), new.get(key)))
    for key in ("interpreter", "platform"):
        if old.get(key) != new.get(key):
            notes.append("%s differs; cross-machine comparison is indicative only" % key)
    confidence = "high"
    if old.get("confidence") != "high" or new.get("confidence") != "high":
        confidence = new.get("confidence") if new.get("confidence") != "high" else old.get("confidence")
    if notes:
        confidence = "low" if confidence == "high" else confidence
    return {
        "schema_version": SCHEMA_VERSION,
        "old_label": old.get("label"),
        "new_label": new.get("label"),
        "added": added,
        "removed": removed,
        "by_severity": grouped,
        "max_severity": top,
        "confidence": confidence,
        "notes": notes,
        "old_digest": old.get("capability_digest"),
        "new_digest": new.get("capability_digest"),
    }
