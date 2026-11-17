from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from capdiff import core  # noqa: E402


class NormalizerTests(unittest.TestCase):
    def setUp(self):
        self.ctx = {
            "root": "/proj/root",
            "home": "/home/alice",
            "ignore": core.build_ignore_prefixes("/proj/root", "/pkg/capdiff"),
        }

    def test_path_tokens(self):
        n = lambda p: core.normalize_path(p, "/proj/root", "/home/alice")
        self.assertEqual(n("data.txt"), "$ROOT/data.txt")
        self.assertEqual(n("a/../b.txt"), "$ROOT/b.txt")
        self.assertEqual(n("/proj/root/x.py"), "$ROOT/x.py")
        self.assertEqual(n("/home/alice/.ssh/id_rsa"), "$HOME/.ssh/id_rsa")
        self.assertEqual(n("/etc/passwd"), "$ABS/etc/passwd")

    def test_path_is_purely_lexical_and_rejects_fds(self):
        self.assertIsNone(core.normalize_path(3, "/proj/root", "/home/alice"))
        self.assertIsNone(core.normalize_path(True, "/proj/root", "/home/alice"))
        self.assertIsNone(core.normalize_path(object(), "/proj/root", "/home/alice"))

    def test_unicode_nfc(self):
        a = core.normalize_path("caf\u00e9/x.txt", "/proj/root", "/home/alice")
        b = core.normalize_path("cafe\u0301/x.txt", "/proj/root", "/home/alice")
        self.assertEqual(a, b)

    def test_ignored_interpreter_paths(self):
        caps, _, _, _ = core.normalize_event(
            "open", ("/usr/lib/python3.10/os.py", "r", 0), self.ctx
        )
        self.assertEqual(caps, [])

    def test_ignored_pyc_and_dev_null(self):
        for path in ("/proj/root/mod/__pycache__/x.pyc", "/dev/urandom", "/dev/null"):
            caps, _, _, _ = core.normalize_event("open", (path, "r", 0), self.ctx)
            self.assertEqual(caps, [], path)

    def test_open_modes(self):
        read, _, _, _ = core.normalize_event("open", ("/proj/root/a", "r", 0), self.ctx)
        write, _, _, _ = core.normalize_event("open", ("/proj/root/a", "w", 1), self.ctx)
        self.assertEqual(read, ["file:read:$ROOT/a"])
        self.assertEqual(write, ["file:write:$ROOT/a"])

    def test_fd_open_is_opaque_not_guessed(self):
        caps, _, _, note = core.normalize_event("open", (3, "r", 0), self.ctx)
        self.assertEqual(caps, ["file:unknown:fd-or-opaque"])
        self.assertTrue(note)

    def test_socket_and_dns_are_distinct(self):
        conn, _, _, _ = core.normalize_event(
            "socket.connect", (None, ("api.example", 443)), self.ctx
        )
        dns, _, _, _ = core.normalize_event(
            "socket.getaddrinfo", ("api.example", 443, 0, 0, 0), self.ctx
        )
        self.assertEqual(conn, ["net:connect:api.example:443"])
        self.assertEqual(dns, ["net:dns:api.example:443"])
        self.assertNotEqual(conn, dns)

    def test_subprocess_argv_is_hashed_never_stored(self):
        caps, _, _, _ = core.normalize_event(
            "subprocess.Popen", ("/bin/sh", ["/bin/sh", "-c", "SECRET123"], None, None), self.ctx
        )
        self.assertTrue(any(c.startswith("proc:exec:") for c in caps))
        self.assertTrue(any(c.startswith("proc:argv:") for c in caps))
        self.assertNotIn("SECRET123", core.canonical_json(caps))

    def test_string_argv_flagged_as_shell(self):
        caps, _, _, _ = core.normalize_event(
            "subprocess.Popen", (None, "curl http://x", None, None), self.ctx
        )
        self.assertIn("proc:shell:string-form", caps)

    def test_native_import_sets_flag(self):
        caps, _, native, note = core.normalize_event(
            "import", ("ctypes", "/usr/lib/python3.10/lib-dynload/_ctypes.so", None, None, None),
            self.ctx,
        )
        self.assertTrue(native)
        self.assertIn("native:import:ctypes", caps)
        self.assertIn("native", note.lower())

    def test_stdlib_import_ignored(self):
        caps, _, native, _ = core.normalize_event(
            "import", ("json.decoder", "/usr/lib/python3.10/json/decoder.py", None, None, None),
            self.ctx,
        )
        self.assertEqual(caps, [])
        self.assertFalse(native)

    def test_post_action_events_are_observations(self):
        self.assertEqual(core.EVENT_CLASSES["os.stat"], "post")
        self.assertEqual(core.EVENT_CLASSES["open"], "pre")
        caps, timing, _, _ = core.normalize_event("exec", ("x",), self.ctx)
        self.assertEqual(timing, "post")
        self.assertEqual(caps, [])

    def test_unknown_event_is_opaque_and_never_raises(self):
        for spec in [
            ("some.future.event", (object(),)),
            ("open", ()),
            ("socket.connect", (None, object())),
            ("import", (None, None)),
            ("os.rename", ()),
            ("subprocess.Popen", ()),
        ]:
            with self.subTest(event=spec[0]):
                caps, _, _, _ = core.normalize_event(*spec, self.ctx)
                self.assertIsInstance(caps, list)

    def test_severity_classification(self):
        self.assertEqual(core.severity("net:connect:x:443"), "high")
        self.assertEqual(core.severity("proc:exec:sh"), "high")
        self.assertEqual(core.severity("native:import:ctypes"), "high")
        self.assertEqual(core.severity("file:write:$ABS/etc/x"), "high")
        self.assertEqual(core.severity("file:read:$ABS/etc/x"), "medium")
        self.assertEqual(core.severity("file:read:$ROOT/x"), "low")
        self.assertEqual(core.severity("import:requests"), "medium")

    def test_credential_path_is_high_even_inside_root(self):
        self.assertEqual(core.severity("file:read:$ROOT/.env"), "high")

    def test_canonical_json_is_deterministic(self):
        a = {"b": 1, "a": [2, {"z": 3, "y": 4}]}
        b = {"a": [2, {"y": 4, "z": 3}], "b": 1}
        self.assertEqual(core.canonical_json(a), core.canonical_json(b))

    def test_digest_invalidates_on_schema_or_policy_change(self):
        caps = ["file:read:$ROOT/a"]
        d1 = core.capability_digest(caps)
        self.assertNotEqual(d1, core.capability_digest(caps + ["net:dns:x:53"]))
        self.assertNotEqual(d1, core.capability_digest(caps, allow_native=True))
        self.assertNotEqual(d1, core.capability_digest(caps, normalizer_version="9.9.9"))


if __name__ == "__main__":
    unittest.main()
