from __future__ import annotations

import json
import os
import random
import string
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from capdiff import core  # noqa: E402

ALPHABET = string.ascii_letters + string.digits + "/._- $%&<>'\"\\\n\t" + "é漢🙂\u0301"


def rand_text(rng, n=None):
    return "".join(rng.choice(ALPHABET) for _ in range(n or rng.randint(0, 80)))


class FuzzTests(unittest.TestCase):
    def setUp(self):
        self.ctx = {
            "root": "/proj/root",
            "home": "/home/alice",
            "ignore": core.build_ignore_prefixes("/proj/root", "/pkg/capdiff"),
        }

    def test_normalize_path_never_raises_on_random_input(self):
        rng = random.Random(20261110)
        for _ in range(3000):
            value = rng.choice([
                rand_text(rng), rand_text(rng, 5000), b"/tmp/x", b"\xff\xfe",
                rng.randint(-5, 10**6), None, object(), 3.14, True,
            ])
            out = core.normalize_path(value, "/proj/root", "/home/alice")
            self.assertTrue(out is None or isinstance(out, str))

    def test_normalize_event_never_raises_and_is_deterministic(self):
        rng = random.Random(4242)
        events = list(core.EVENT_CLASSES.keys()) + ["totally.unknown", "", "capdiff.boot"]
        for _ in range(4000):
            event = rng.choice(events)
            args = tuple(
                rng.choice([
                    rand_text(rng), rand_text(rng, 2000), rng.randint(-3, 99999),
                    None, b"bytes", object(), (rand_text(rng, 10), 443),
                    [rand_text(rng, 6), rand_text(rng, 6)],
                ])
                for _ in range(rng.randint(0, 5))
            )
            first = core.normalize_event(event, args, self.ctx)
            second = core.normalize_event(event, args, self.ctx)
            self.assertEqual(first, second)
            caps, timing, native, note = first
            self.assertIsInstance(caps, list)
            self.assertTrue(all(isinstance(c, str) for c in caps))
            self.assertIn(timing, (None, "pre", "post"))
            self.assertIsInstance(native, bool)
            self.assertIsInstance(note, str)
            for cap in caps:
                self.assertNotIn("\n", cap)

    def test_severity_never_raises_and_is_stable(self):
        rng = random.Random(99)
        for _ in range(2000):
            cap = rand_text(rng)
            self.assertEqual(core.severity(cap), core.severity(cap))
            self.assertIn(core.severity(cap), ("high", "medium", "low", "info"))

    def test_diff_is_deterministic_and_set_consistent(self):
        rng = random.Random(777)
        universe = ["file:read:$ROOT/%s" % rand_text(rng, 12) for _ in range(120)]
        universe += ["net:connect:h:443", "proc:exec:sh", "env:exposure:abc",
                     "native:import:ctypes", "file:read:$ABS/etc/passwd"]
        for _ in range(400):
            a = {"label": "a", "capabilities": rng.sample(universe, rng.randint(0, 40)),
                 "confidence": "high", "normalizer_version": core.NORMALIZER_VERSION,
                 "schema_version": core.SCHEMA_VERSION}
            b = {"label": "b", "capabilities": rng.sample(universe, rng.randint(0, 40)),
                 "confidence": "high", "normalizer_version": core.NORMALIZER_VERSION,
                 "schema_version": core.SCHEMA_VERSION}
            result = core.diff_receipts(a, b)
            self.assertEqual(core.canonical_json(result),
                             core.canonical_json(core.diff_receipts(a, b)))
            self.assertEqual(set(result["added"]), set(b["capabilities"]) - set(a["capabilities"]))
            self.assertEqual(set(result["removed"]), set(a["capabilities"]) - set(b["capabilities"]))
            self.assertFalse(set(result["added"]) & set(result["removed"]))
            counted = sum(len(v) for v in result["by_severity"].values())
            self.assertEqual(counted, len(result["added"]))

    def test_canonical_json_roundtrip_and_no_nan(self):
        rng = random.Random(31337)
        for _ in range(300):
            obj = {
                rand_text(rng, 8): [
                    rand_text(rng), rng.randint(0, 100), None, True,
                    {rand_text(rng, 5): rand_text(rng, 9)},
                ]
                for _ in range(6)
            }
            text = core.canonical_json(obj)
            self.assertEqual(json.loads(text), obj)
            self.assertEqual(text, core.canonical_json(json.loads(text)))

    def test_receipt_builder_handles_oversized_capability_sets(self):
        caps = ["file:read:$ROOT/f%d" % i for i in range(core.MAX_CAPABILITIES + 500)]
        receipt = core.build_receipt("x", ["python"], caps, ["PATH"], {}, 0,
                                     False, False, [], ("a",))
        self.assertLessEqual(len(receipt["capabilities"]), core.MAX_CAPABILITIES + 1)
        self.assertTrue(receipt["observation_budget_exceeded"])

    def test_renderers_never_raise_on_adversarial_strings(self):
        result = {
            "old_label": "<&'", "new_label": "'\"><script>",
            "confidence": "high", "max_severity": "high",
            "added": ["<script>&%s</script>"],
            "removed": ["x&y"],
            "by_severity": {"high": ["<script>&%s</script>"], "medium": [], "low": []},
            "notes": ["100% & <b>"],
            "old_digest": "a", "new_digest": "b",
        }
        self.assertIsInstance(core.render_text_diff(result), str)
        self.assertIsInstance(core.render_html_diff(result), str)
        self.assertIsInstance(core.render_badge(result), str)


if __name__ == "__main__":
    unittest.main()
