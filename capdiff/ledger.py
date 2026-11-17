"""capdiff.ledger — artifact persistence and the hash-chained approval log.

Deep module: one append/read interface over an append-only JSONL chain. Every
filesystem effect in capdiff is localized here, which makes the invariants
testable without a child process.
"""
from __future__ import annotations

import contextlib
import json
import os
import stat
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

def state_dir(root) -> Path:
    return Path(root) / ".capdiff"


def ledger_path(root) -> Path:
    return state_dir(root) / "ledger.jsonl"


def receipts_dir(root) -> Path:
    return state_dir(root) / "receipts"


def env_sidecar_path(root, label: str) -> Path:
    """Private (0600) store of exact env NAMES, never part of a receipt.

    Needed for enforcement-time scrubbing. Kept out of receipts so a receipt
    can be committed or shared without leaking the host's environment layout.
    """
    return state_dir(root) / "env" / ("%s.json" % label)


def atomic_write(path: Path, text: str, mode: int = 0o600,
                 secure_parent: bool = True) -> None:
    """Atomically replace a file.

    `secure_parent` hardens the *directory* to 0700. That is correct for
    capdiff's own state files but must NEVER be applied to a user-supplied
    report path: chmod'ing someone's working directory is an unsafe side
    effect. Callers writing shareable artifacts pass secure_parent=False.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    if secure_parent:
        try:
            os.chmod(path.parent, 0o700)
        except OSError:
            pass
    fd, tmp = tempfile.mkstemp(prefix=".capdiff-tmp-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, str(path))
        try:
            dir_fd = os.open(str(path.parent), os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        except OSError:
            pass
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass


def record_hash(record: dict) -> str:
    payload = {k: v for k, v in record.items() if k != "hash"}
    return sha256_text(canonical_json(payload))


def read_ledger(root) -> list:
    """Return verified records. Raises LedgerError on ANY inconsistency."""
    path = ledger_path(root)
    if not path.exists():
        return []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise LedgerError("ledger unreadable: %s" % exc)
    records = []
    prev = GENESIS
    for index, line in enumerate(lines):
        if not line.strip():
            raise LedgerError("blank line in ledger at %d" % index)
        try:
            record = json.loads(line)
        except ValueError as exc:
            raise LedgerError("invalid JSON at ledger index %d: %s" % (index, exc))
        expected_keys = {"seq", "type", "ts", "actor", "payload", "prev", "hash"}
        if set(record.keys()) != expected_keys:
            raise LedgerError("unexpected keys at ledger index %d" % index)
        if record["seq"] != index:
            raise LedgerError("non-linear sequence at index %d" % index)
        if record["prev"] != prev:
            raise LedgerError("broken hash chain at index %d" % index)
        if record["hash"] != record_hash(record):
            raise LedgerError("record hash mismatch at index %d" % index)
        records.append(record)
        prev = record["hash"]
    return records


try:
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - Windows
    _fcntl = None


def head_path(root) -> Path:
    return state_dir(root) / "ledger.head"


@contextlib.contextmanager
def _ledger_lock(root):
    """Serialize ledger writers. POSIX flock; Windows degrades to no lock.

    The lock is a separate file so it never participates in the atomic rename
    of the ledger itself.
    """
    if _fcntl is None:
        yield
        return
    path = state_dir(root) / "ledger.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(path, "a+", encoding="utf-8")
    try:
        # The lock file is capdiff state too. On filesystems with a permissive
        # umask, open() would otherwise leave it world-readable/writable.
        try:
            os.fchmod(handle.fileno(), 0o600)
        except OSError:
            pass
        _fcntl.flock(handle.fileno(), _fcntl.LOCK_EX)
        yield
    finally:
        _fcntl.flock(handle.fileno(), _fcntl.LOCK_UN)
        handle.close()


def append_ledger(root, kind: str, payload: dict, actor: str) -> dict:
    """Append exactly one canonical JSONL record under an exclusive lock.

    Previously this re-read and rewrote the whole file, so two concurrent
    `capdiff record` processes silently lost one another's entries. The file
    format, hash chain, record shape and error messages are unchanged.
    """
    with _ledger_lock(root):
        records = read_ledger(root)
        prev = records[-1]["hash"] if records else GENESIS
        record = {
            "seq": len(records),
            "type": kind,
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "actor": actor,
            "payload": payload,
            "prev": prev,
        }
        record["hash"] = record_hash(record)
        path = ledger_path(root)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(path.parent, 0o700)
        except OSError:
            pass
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(canonical_json(record) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
        atomic_write(head_path(root), canonical_json({
            "seq": record["seq"], "hash": record["hash"],
        }) + "\n")
    return record


def verify_head(root, records) -> str:
    """Compare the chain head against a sealed anchor file.

    A hash chain detects modification of retained records but cannot detect
    truncation of its own tail. This anchor lets `capdiff verify` detect it,
    as long as the anchor itself was stored out of band. A process running as
    the same user can rewrite BOTH files, so this is tamper-evidence, not a
    security boundary.
    """
    path = head_path(root)
    if not path.is_file():
        return "no anchor: truncation cannot be detected; store the head in CI"
    if not records:
        return "empty chain"
    doc = json.loads(path.read_text(encoding="utf-8"))
    head = records[-1]
    if doc.get("seq") != head["seq"] or doc.get("hash") != head["hash"]:
        raise LedgerError("ledger head does not match sealed anchor (truncation or rollback)")
    return "anchor ok, %d records" % len(records)


def find_approval(root, digest: str):
    for record in reversed(read_ledger(root)):
        payload = record["payload"]
        if record["type"] != "approval":
            continue
        if payload.get("capability_digest") != digest:
            continue
        if payload.get("schema_version") != SCHEMA_VERSION:
            return None
        if payload.get("normalizer_version") != NORMALIZER_VERSION:
            return None
        return record
    return None


def approval_is_valid(root, receipt: dict) -> bool:
    """An approval covers exactly one canonical capability set."""
    try:
        records = read_ledger(root)
    except LedgerError:
        return False
    digest = receipt.get("capability_digest")
    if receipt.get("confidence") == "error":
        return False
    if receipt.get("native_code_detected") and not receipt.get("policy", {}).get("allow_native"):
        return False
    for record in reversed(records):
        if record["type"] != "approval":
            continue
        payload = record["payload"]
        if payload.get("capability_digest") != digest:
            continue
        if payload.get("schema_version") != SCHEMA_VERSION:
            return False
        if payload.get("normalizer_version") != NORMALIZER_VERSION:
            return False
        return True
    return False


def load_receipt(root, label: str) -> dict:
    path = receipts_dir(root) / ("%s.json" % label)
    if not path.is_file():
        raise UsageError("no receipt named %r (looked in %s)" % (label, path))
    try:
        receipt = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise LedgerError("receipt %r unreadable: %s" % (label, exc))
    if receipt.get("capability_digest") != capability_digest(
        receipt.get("capabilities", []),
        allow_native=receipt.get("policy", {}).get("allow_native", False),
        normalizer_version=receipt.get("normalizer_version", NORMALIZER_VERSION),
    ):
        raise LedgerError("receipt %r fails its own capability digest" % label)
    return receipt


def save_receipt(root, receipt: dict) -> Path:
    path = receipts_dir(root) / ("%s.json" % receipt["label"])
    atomic_write(path, canonical_json(receipt) + "\n")
    return path


def insecure_state_files(root):
    """Return state files whose permission bits allow access by other users.

    capdiff chmods its own artifacts to 0600 and its state directory to 0700.
    Some mounted filesystems silently ignore chmod. In that case the tool
    cannot make its state private, so it must detect the condition and say so
    instead of implying confidentiality it does not have.
    """
    base = state_dir(root)
    if not base.is_dir():
        return []
    result = []
    for path in sorted(base.rglob("*")):
        if not path.is_file():
            continue
        try:
            mode = stat.S_IMODE(path.stat().st_mode)
        except OSError:
            result.append(str(path))
            continue
        if mode & 0o077:
            result.append(str(path))
    return result


def default_actor() -> str:
    return os.environ.get("CAPDIFF_ACTOR") or os.environ.get("USER") or "unknown"
