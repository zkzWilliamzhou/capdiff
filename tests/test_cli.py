from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from helpers import cli, fresh_root, write_script  # noqa: E402

BENIGN = """import os
here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, 'in.txt'), 'r') as f:
    data = f.read()
with open(os.path.join(here, 'out.txt'), 'w') as f:
    f.write(data)
print('ok')
"""

ESCALATED = BENIGN + """
import socket
try:
    socket.getaddrinfo('example.com', 443)
except OSError:
    pass
"""

ATTACK = """import os
try:
    with open(os.path.join(os.path.expanduser('~'), '.ssh', 'id_rsa'), 'rb') as f:
        print('LEAK', len(f.read()))
except OSError as e:
    print('blocked', type(e).__name__)
"""


class CLITests(unittest.TestCase):
    def setUp(self):
        self.tmp = fresh_root()
        self.root = self.tmp.name
        write_script(self.root, "in.txt", "hello\n")
        write_script(self.root, "app.py", BENIGN)
        write_script(self.root, "app2.py", ESCALATED)
        write_script(self.root, "attack.py", ATTACK)

    def tearDown(self):
        self.tmp.cleanup()

    def _record(self, label, script):
        result = cli(self.root, "record", label, "--", "python3", script)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def test_record_seals_receipt_and_ledger(self):
        self._record("base", "app.py")
        receipt_path = os.path.join(self.root, ".capdiff", "receipts", "base.json")
        self.assertTrue(os.path.isfile(receipt_path))
        self.assertEqual(cli(self.root, "verify").returncode, 0)
        show = cli(self.root, "show", "base", "--json")
        self.assertEqual(show.returncode, 0, show.stderr)
        import json
        doc = json.loads(show.stdout)
        self.assertTrue(any(c.startswith("file:read:$ROOT") for c in doc["capabilities"]))
        self.assertEqual(doc["confidence"], "high")

    def test_diff_detects_escalation_with_distinct_exit_code(self):
        self._record("base", "app.py")
        self._record("next", "app2.py")
        diff = cli(self.root, "diff", "base", "next")
        self.assertEqual(diff.returncode, 3, diff.stdout + diff.stderr)
        self.assertIn("net:dns:example.com:443", diff.stdout)
        self.assertIn("NOT a sandbox", diff.stdout)
        clean = cli(self.root, "diff", "base", "base")
        self.assertEqual(clean.returncode, 0, clean.stdout + clean.stderr)

    def test_gate_fails_until_candidate_is_approved(self):
        self._record("base", "app.py")
        self._record("next", "app2.py")
        self.assertEqual(cli(self.root, "gate", "--baseline", "base", "--candidate", "next").returncode, 3)
        approve = cli(self.root, "approve", "next", "--yes", "--actor", "bob")
        self.assertEqual(approve.returncode, 0, approve.stdout + approve.stderr)
        self.assertEqual(cli(self.root, "gate", "--baseline", "base", "--candidate", "next").returncode, 0)

    def test_gate_passes_for_subset(self):
        self._record("base", "app.py")
        self.assertEqual(cli(self.root, "gate", "--baseline", "base", "--candidate", "base").returncode, 0)

    def test_approve_requires_interactive_or_yes(self):
        self._record("base", "app.py")
        denied = cli(self.root, "approve", "base")
        self.assertIn(denied.returncode, (2, 6), denied.stdout + denied.stderr)

    def test_enforce_blocks_new_capability(self):
        self._record("base", "app.py")
        self.assertEqual(cli(self.root, "approve", "base", "--yes", "--actor", "bob").returncode, 0)
        ok = cli(self.root, "run", "--baseline", "base", "--", "python3", "app.py")
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        attack = cli(self.root, "run", "--baseline", "base", "--", "python3", "attack.py")
        self.assertEqual(attack.returncode, 4, attack.stdout + attack.stderr)
        self.assertIn("refused before execution", attack.stderr)

    def test_enforce_refuses_unapproved_baseline(self):
        self._record("base", "app.py")
        result = cli(self.root, "run", "--baseline", "base", "--", "python3", "app.py")
        self.assertEqual(result.returncode, 6, result.stdout + result.stderr)
        self.assertIn("no valid approval", result.stderr)

    def test_label_path_traversal_rejected(self):
        result = cli(self.root, "record", "../evil", "--", "python3", "app.py")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("invalid label", result.stderr)

    def test_report_writes_html_and_svg(self):
        self._record("base", "app.py")
        self._record("next", "app2.py")
        html = os.path.join(self.root, "r.html")
        svg = os.path.join(self.root, "b.svg")
        result = cli(self.root, "diff", "base", "next", "--html", html, "--badge", svg)
        self.assertEqual(result.returncode, 3)
        self.assertTrue(os.path.isfile(html))
        self.assertTrue(os.path.isfile(svg))
        with open(html, encoding="utf-8") as fh:
            self.assertIn("Security boundary", fh.read())
        with open(svg, encoding="utf-8") as fh:
            self.assertIn("<svg", fh.read())

    def test_record_refuses_to_overwrite_a_sealed_receipt(self):
        self._record("base", "app.py")
        second = cli(self.root, "record", "base", "--", "python3", "app.py")
        self.assertEqual(second.returncode, 2, second.stdout + second.stderr)
        self.assertIn("already sealed", second.stderr)
        forced = cli(self.root, "record", "base", "--force", "--", "python3", "app.py")
        self.assertEqual(forced.returncode, 0, forced.stdout + forced.stderr)
        verify = cli(self.root, "verify")
        self.assertEqual(verify.returncode, 0, verify.stdout + verify.stderr)
        self.assertIn("supersedes", verify.stdout)

    def test_verify_refuses_an_empty_ledger(self):
        empty = cli(self.root, "verify")
        self.assertEqual(empty.returncode, 5, empty.stdout + empty.stderr)
        self.assertIn("no ledger records", empty.stderr)
        allowed = cli(self.root, "verify", "--allow-empty")
        self.assertEqual(allowed.returncode, 0, allowed.stdout + allowed.stderr)

    def test_verify_detects_truncation_using_the_sealed_anchor(self):
        self._record("base", "app.py")
        self._record("next", "app.py")
        path = os.path.join(self.root, ".capdiff", "ledger.jsonl")
        with open(path, "r", encoding="utf-8") as fh:
            lines = fh.readlines()
        with open(path, "w", encoding="utf-8") as fh:
            fh.writelines(lines[:1])
        result = cli(self.root, "verify")
        self.assertEqual(result.returncode, 5, result.stdout + result.stderr)
        self.assertIn("sealed anchor", result.stderr)

    def test_allow_native_cannot_override_an_approved_policy(self):
        self._record("base", "app.py")
        self.assertEqual(cli(self.root, "approve", "base", "--yes", "--actor", "bob").returncode, 0)
        result = cli(self.root, "run", "--baseline", "base", "--allow-native",
                     "--", "python3", "app.py")
        self.assertEqual(result.returncode, 6, result.stdout + result.stderr)
        self.assertIn("conflicts with the approved baseline", result.stderr)

    def test_label_validation_applies_to_every_command(self):
        self._record("base", "app.py")
        for argv in [
            ("show", "../etc"),
            ("diff", "../etc", "base"),
            ("gate", "--baseline", "../etc", "--candidate", "base"),
        ]:
            with self.subTest(argv=argv):
                result = cli(self.root, *argv)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)

    def test_allow_unapproved_requires_an_explicit_environment_switch(self):
        self._record("base", "app.py")
        result = cli(self.root, "run", "--baseline", "base", "--allow-unapproved",
                     "--", "python3", "app.py")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("CAPDIFF_ALLOW_UNAPPROVED", result.stderr)

    def test_verify_reports_tampered_ledger(self):
        self._record("base", "app.py")
        path = os.path.join(self.root, ".capdiff", "ledger.jsonl")
        import json
        with open(path, "r", encoding="utf-8") as fh:
            lines = fh.readlines()
        doc = json.loads(lines[0])
        doc["payload"]["injected"] = True
        lines[0] = json.dumps(doc, sort_keys=True, separators=(",", ":")) + "\n"
        with open(path, "w", encoding="utf-8") as fh:
            fh.writelines(lines)
        self.assertEqual(cli(self.root, "verify").returncode, 5)


if __name__ == "__main__":
    unittest.main()
