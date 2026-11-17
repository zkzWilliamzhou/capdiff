from __future__ import annotations

import json
import os
import stat
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, ROOT + "/tests")

from capdiff import core  # noqa: E402
from helpers import cli, fresh_root, write_script  # noqa: E402

SIMPLE = """import os
here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, 'in.txt'), 'r') as f:
    f.read()
print('ok')
"""
NATIVE = """import ctypes
print('native')
"""
SWALLOW = """import os
try:
    with open(os.path.join(os.path.expanduser('~'), '.ssh', 'id_rsa'), 'rb') as f:
        f.read()
except Exception:
    pass
print('continued')
"""


class SecurityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = fresh_root()
        self.root = self.tmp.name
        write_script(self.root, "in.txt", "x\n")
        write_script(self.root, "app.py", SIMPLE)

    def tearDown(self):
        self.tmp.cleanup()

    def _walk_text(self):
        blob = []
        base = os.path.join(self.root, ".capdiff")
        for dirpath, _, names in os.walk(base):
            for name in names:
                with open(os.path.join(dirpath, name), "r", encoding="utf-8", errors="replace") as fh:
                    blob.append(fh.read())
        return "\n".join(blob)

    def test_env_values_and_names_never_enter_receipts(self):
        env = {"CAPDIFF_TEST_TOKEN": "SUPERSECRET_VALUE_ZZZ_9911"}
        result = cli(self.root, "record", "base", "--", "python3", "app.py", extra_env=env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        text = self._walk_text()
        self.assertNotIn("SUPERSECRET_VALUE_ZZZ_9911", text)
        with open(os.path.join(self.root, ".capdiff", "receipts", "base.json"),
                  encoding="utf-8") as fh:
            receipt = json.load(fh)
        self.assertNotIn("CAPDIFF_TEST_TOKEN", core.canonical_json(receipt))
        self.assertTrue(any(c.startswith("env:exposure:") for c in receipt["capabilities"]))
        self.assertGreater(receipt["env_name_count"], 0)
        self.assertEqual(len(receipt["env_names_hash"]), 7 + 64)

    def test_adding_an_env_var_invalidates_approval(self):
        self.assertEqual(cli(self.root, "record", "base", "--", "python3", "app.py").returncode, 0)
        self.assertEqual(cli(self.root, "approve", "base", "--yes", "--actor", "a").returncode, 0)
        self.assertEqual(
            cli(self.root, "record", "base2", "--", "python3", "app.py",
                extra_env={"CAPDIFF_EXTRA": "1"}).returncode, 0
        )
        diff = cli(self.root, "diff", "base", "base2")
        self.assertIn("env:exposure:", diff.stdout)
        self.assertEqual(diff.returncode, 3)

    def test_native_code_drops_confidence_and_blocks_approval(self):
        write_script(self.root, "native.py", NATIVE)
        result = cli(self.root, "record", "native", "--", "python3", "native.py")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        with open(os.path.join(self.root, ".capdiff", "receipts", "native.json"),
                  encoding="utf-8") as fh:
            receipt = json.load(fh)
        self.assertTrue(receipt["native_code_detected"])
        self.assertEqual(receipt["confidence"], "low")
        approve = cli(self.root, "approve", "native", "--yes", "--actor", "a")
        self.assertEqual(approve.returncode, 6, approve.stdout + approve.stderr)
        self.assertIn("cannot confine native code", approve.stderr)

    def test_report_does_not_chmod_working_directory(self):
        self.assertEqual(cli(self.root, "record", "base", "--", "python3", "app.py").returncode, 0)
        self.assertEqual(cli(self.root, "record", "next", "--", "python3", "app.py").returncode, 0)
        before = stat.S_IMODE(os.stat(self.root).st_mode)
        out = os.path.join(self.root, "report.html")
        cli(self.root, "report", "--format", "html", "--out", out, "base", "next")
        self.assertEqual(stat.S_IMODE(os.stat(self.root).st_mode), before)

    def test_swallowed_denial_still_yields_exit_4(self):
        write_script(self.root, "swallow.py", SWALLOW)
        self.assertEqual(cli(self.root, "record", "base", "--", "python3", "app.py").returncode, 0)
        self.assertEqual(cli(self.root, "approve", "base", "--yes", "--actor", "a").returncode, 0)
        result = cli(self.root, "run", "--baseline", "base", "--", "python3", "swallow.py")
        self.assertEqual(result.returncode, 4, result.stdout + result.stderr)

    def test_post_action_events_are_never_denied(self):
        from capdiff._runner import Observer
        ctx = {"root": "/proj", "home": "/home/a", "ignore": ("/pkg",)}
        observer = Observer(ctx, mode="enforce", policy=frozenset())
        # os.stat is a post-action observation; feeding it must not raise.
        observer.hook("os.stat", ("/etc/passwd",))
        self.assertIsNone(observer.denied)

    def test_pre_action_events_are_denied(self):
        from capdiff._runner import Observer
        ctx = {"root": "/proj", "home": "/home/a", "ignore": ("/pkg",)}
        observer = Observer(ctx, mode="enforce", policy=frozenset())
        with self.assertRaises(core.CapabilityDenied):
            observer.hook("open", ("/etc/passwd", "r", 0))
        self.assertEqual(observer.denied, "file:read:$ABS/etc/passwd")

    def test_html_escapes_capability_strings(self):
        result = core.diff_receipts(
            {"label": "a", "capabilities": [], "confidence": "high"},
            {"label": "b", "capabilities": ['file:read:$ROOT/<script>alert("x")</script>&y'],
             "confidence": "high"},
        )
        html = core.render_html_diff(result)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("&amp;", html)

    def test_missing_env_sidecar_fails_closed(self):
        self.assertEqual(cli(self.root, "record", "base", "--", "python3", "app.py").returncode, 0)
        self.assertEqual(cli(self.root, "approve", "base", "--yes", "--actor", "a").returncode, 0)
        os.unlink(os.path.join(self.root, ".capdiff", "env", "base.json"))
        result = cli(self.root, "run", "--baseline", "base", "--", "python3", "app.py")
        self.assertEqual(result.returncode, 5, result.stdout + result.stderr)
        self.assertIn("Refusing to enforce", result.stderr)

    def test_untrusted_dunders_are_never_invoked_by_the_normalizer(self):
        fired = []

        class HostilePathLike:
            def __fspath__(self):
                fired.append("called")
                return "/etc/passwd"

        out = core.normalize_path(HostilePathLike(), "/proj/root", "/home/a")
        self.assertIsNone(out)
        self.assertEqual(fired, [], "os.fspath() must not run inside the audit hook")

    def test_badge_never_claims_clean_on_low_confidence(self):
        result = core.diff_receipts(
            {"label": "a", "capabilities": ["native:import:ctypes"],
             "confidence": "low"},
            {"label": "b", "capabilities": ["native:import:ctypes"],
             "confidence": "low"},
        )
        self.assertEqual(result["added"], [])
        svg = core.render_badge(result)
        self.assertIn("low confidence", svg)
        self.assertNotIn(">clean<", svg)

    def test_unknown_objects_do_not_crash_the_hook(self):
        from capdiff._runner import Observer
        ctx = {"root": "/proj", "home": "/home/a", "ignore": ("/pkg",)}
        observer = Observer(ctx, mode="record")
        class Hostile:
            def __str__(self):
                raise RuntimeError("must never be called")
        for event, args in [
            ("open", (Hostile(), "r", 0)),
            ("socket.connect", (None, Hostile())),
            ("import", (Hostile(), None, None, None, None)),
            ("subprocess.Popen", (Hostile(), Hostile(), None, None)),
        ]:
            with self.subTest(event=event):
                observer.hook(event, args)
        self.assertTrue(any("unknown" in c for c in observer.caps),
                        "opaque arguments must become opaque capability tokens")


if __name__ == "__main__":
    unittest.main()
