from __future__ import annotations

import json
import os
import stat
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from capdiff import core  # noqa: E402


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="capdiff-ledger-")
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_empty_ledger_is_valid(self):
        self.assertEqual(core.read_ledger(self.root), [])

    def test_append_and_verify_chain(self):
        for i in range(5):
            core.append_ledger(self.root, "receipt", {"n": i}, "alice")
        records = core.read_ledger(self.root)
        self.assertEqual(len(records), 5)
        self.assertEqual([r["seq"] for r in records], list(range(5)))
        for a, b in zip(records, records[1:]):
            self.assertEqual(b["prev"], a["hash"])

    def test_modifying_a_record_is_detected(self):
        core.append_ledger(self.root, "receipt", {"n": 1}, "alice")
        core.append_ledger(self.root, "approval", {"n": 2}, "alice")
        path = core.ledger_path(self.root)
        lines = path.read_text(encoding="utf-8").splitlines()
        doc = json.loads(lines[0])
        doc["payload"]["n"] = 999
        lines[0] = core.canonical_json(doc)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        with self.assertRaises(core.LedgerError):
            core.read_ledger(self.root)

    def test_reordering_is_detected(self):
        for i in range(3):
            core.append_ledger(self.root, "receipt", {"n": i}, "alice")
        path = core.ledger_path(self.root)
        lines = path.read_text(encoding="utf-8").splitlines()
        lines[0], lines[1] = lines[1], lines[0]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        with self.assertRaises(core.LedgerError):
            core.read_ledger(self.root)

    def test_truncation_of_tail_is_detectable_via_external_head(self):
        for i in range(4):
            core.append_ledger(self.root, "receipt", {"n": i}, "alice")
        head_before = core.read_ledger(self.root)[-1]["hash"]
        path = core.ledger_path(self.root)
        lines = path.read_text(encoding="utf-8").splitlines()
        path.write_text("\n".join(lines[:2]) + "\n", encoding="utf-8")
        # A hash chain alone cannot detect truncation of its own tail: the
        # surviving prefix is internally valid. A caller that stored the head
        # (e.g. CI) must compare it and fail closed.
        records = core.read_ledger(self.root)
        self.assertEqual(len(records), 2)
        self.assertNotEqual(records[-1]["hash"], head_before)

    def test_blank_line_and_extra_keys_rejected(self):
        core.append_ledger(self.root, "receipt", {"n": 1}, "alice")
        path = core.ledger_path(self.root)
        original = path.read_text(encoding="utf-8")
        path.write_text(original + "\n", encoding="utf-8")
        with self.assertRaises(core.LedgerError):
            core.read_ledger(self.root)
        path.write_text(original, encoding="utf-8")
        doc = json.loads(original.strip())
        doc["forged"] = True
        doc["hash"] = core.record_hash({k: v for k, v in doc.items() if k != "hash"})
        path.write_text(core.canonical_json(doc) + "\n", encoding="utf-8")
        with self.assertRaises(core.LedgerError):
            core.read_ledger(self.root)

    def test_atomic_write_secure_parent_is_opt_in(self):
        safe = core.Path(self.root) / "public" / "report.html"
        before = stat.S_IMODE(os.stat(self.root).st_mode)
        core.atomic_write(safe, "hi", mode=0o644, secure_parent=False)
        self.assertEqual(stat.S_IMODE(os.stat(self.root).st_mode), before)
        self.assertNotEqual(stat.S_IMODE(os.stat(safe.parent).st_mode), 0o700)
        inner = core.Path(self.root) / "state" / "ledger"
        core.atomic_write(inner, "x")
        self.assertEqual(stat.S_IMODE(os.stat(inner.parent).st_mode), 0o700)

    def test_receipt_self_digest_detects_tampering(self):
        receipt = core.build_receipt(
            "x", ["python", "a.py"], ["file:read:$ROOT/a"], ["PATH"],
            {"open": 1}, 0, False, False, [], ("a",),
        )
        core.save_receipt(self.root, receipt)
        loaded = core.load_receipt(self.root, "x")
        self.assertEqual(loaded["capability_digest"], receipt["capability_digest"])
        # Tamper with the capability list on disk.
        path = core.receipts_dir(self.root) / "x.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["capabilities"].append("net:connect:evil.example:443")
        path.write_text(core.canonical_json(doc) + "\n", encoding="utf-8")
        with self.assertRaises(core.LedgerError):
            core.load_receipt(self.root, "x")

    def test_approval_invalidates_when_set_changes(self):
        caps = ["file:read:$ROOT/a"]
        receipt = core.build_receipt(
            "x", ["python"], caps, ["PATH"], {}, 0, False, False, [], ("a",)
        )
        core.save_receipt(self.root, receipt)
        self.assertFalse(core.approval_is_valid(self.root, receipt))
        core.append_ledger(self.root, "approval", {
            "label": "x",
            "schema_version": core.SCHEMA_VERSION,
            "normalizer_version": core.NORMALIZER_VERSION,
            "capability_digest": receipt["capability_digest"],
            "capabilities": caps,
        }, "alice")
        self.assertTrue(core.approval_is_valid(self.root, receipt))
        changed = dict(receipt)
        changed["capability_digest"] = core.capability_digest(caps + ["net:dns:x:53"])
        self.assertFalse(core.approval_is_valid(self.root, changed))

    def test_concurrent_appends_do_not_lose_records(self):
        import threading
        total = 40
        errors = []

        def worker(i):
            try:
                core.append_ledger(self.root, "receipt", {"n": i}, "alice")
            except Exception as exc:  # pragma: no cover - diagnostic
                errors.append(repr(exc))

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(total)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        records = core.read_ledger(self.root)
        self.assertEqual(len(records), total)
        self.assertEqual(sorted(r["payload"]["n"] for r in records), list(range(total)))
        status = core.verify_head(self.root, records)
        self.assertIn("anchor ok", status)

    def test_head_anchor_detects_rollback(self):
        for i in range(3):
            core.append_ledger(self.root, "receipt", {"n": i}, "alice")
        records = core.read_ledger(self.root)
        path = core.ledger_path(self.root)
        lines = path.read_text(encoding="utf-8").splitlines()
        path.write_text("\n".join(lines[:1]) + "\n", encoding="utf-8")
        with self.assertRaises(core.LedgerError):
            core.verify_head(self.root, core.read_ledger(self.root))
        self.assertEqual(len(records), 3)

    def test_state_files_are_private_when_the_filesystem_honors_chmod(self):
        core.append_ledger(self.root, "receipt", {"n": 1}, "alice")
        receipt = core.build_receipt("x", ["python"], ["file:read:$ROOT/a"],
                                     ["PATH"], {}, 0, False, False, [], ("a",))
        core.save_receipt(self.root, receipt)
        self.assertEqual(core.insecure_state_files(self.root), [])

    def test_insecure_state_files_flags_a_broad_mode(self):
        core.append_ledger(self.root, "receipt", {"n": 1}, "alice")
        loose = core.state_dir(self.root) / "loose.json"
        loose.write_text("{}\n", encoding="utf-8")
        os.chmod(loose, 0o644)
        flagged = core.insecure_state_files(self.root)
        self.assertIn(str(loose), flagged)

    def test_approval_refused_for_native_without_allow_native(self):
        receipt = core.build_receipt(
            "x", ["python"], ["file:read:$ROOT/a"], ["PATH"], {}, 0,
            False, True, [], ("a",),
        )
        core.append_ledger(self.root, "approval", {
            "label": "x",
            "schema_version": core.SCHEMA_VERSION,
            "normalizer_version": core.NORMALIZER_VERSION,
            "capability_digest": receipt["capability_digest"],
            "capabilities": receipt["capabilities"],
        }, "alice")
        self.assertFalse(core.approval_is_valid(self.root, receipt))


if __name__ == "__main__":
    unittest.main()
