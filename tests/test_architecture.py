"""Prove the architecture pass changed structure, not behavior."""
from __future__ import annotations

import ast
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from capdiff import core, ledger, model, normalization, render, _base  # noqa: E402


def read_text(path):
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


class ArchitectureTests(unittest.TestCase):
    def test_facade_contains_no_function_definitions(self):
        path = os.path.join(ROOT, "capdiff", "core.py")
        tree = ast.parse(read_text(path))
        defs = [n.name for n in tree.body
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
        self.assertEqual(defs, [], "core.py must be a pure facade with no logic")

    def test_every_legacy_name_is_still_exported(self):
        required = [
            "SCHEMA_VERSION", "NORMALIZER_VERSION", "GENESIS", "EVENT_BUDGET",
            "MAX_CAPABILITIES", "EXIT_OK", "EXIT_ERROR", "EXIT_USAGE",
            "EXIT_ESCALATION", "EXIT_DENIED", "EXIT_LEDGER", "EXIT_CONFIDENCE",
            "SECRET_ENV_RE", "CREDENTIAL_PATH_RE", "NATIVE_SUFFIXES",
            "NATIVE_MODULES", "STDLIB", "EVENT_CLASSES", "DEV_NULL_PATHS",
            "CapabilityDenied", "LedgerError", "UsageError", "Path",
            "canonical_json", "sha256_text", "short_hash", "normalize_path",
            "normalize_event", "is_ignored_path", "build_ignore_prefixes",
            "severity", "SEVERITY_ORDER", "capability_digest", "build_receipt",
            "diff_receipts", "state_dir", "ledger_path", "receipts_dir",
            "env_sidecar_path", "atomic_write", "record_hash", "read_ledger",
            "append_ledger", "verify_head", "find_approval", "approval_is_valid",
            "load_receipt", "save_receipt", "default_actor", "BOUNDARY",
            "render_text_diff", "render_html_diff", "render_badge",
        ]
        for name in required:
            with self.subTest(name=name):
                self.assertTrue(hasattr(core, name))
                self.assertIn(name, core.__all__)

    def test_facade_reexports_are_identical_objects(self):
        pairs = [
            (core.normalize_event, normalization.normalize_event),
            (core.normalize_path, normalization.normalize_path),
            (core.build_ignore_prefixes, normalization.build_ignore_prefixes),
            (core.severity, model.severity),
            (core.capability_digest, model.capability_digest),
            (core.build_receipt, model.build_receipt),
            (core.diff_receipts, model.diff_receipts),
            (core.append_ledger, ledger.append_ledger),
            (core.read_ledger, ledger.read_ledger),
            (core.atomic_write, ledger.atomic_write),
            (core.load_receipt, ledger.load_receipt),
            (core.render_text_diff, render.render_text_diff),
            (core.render_html_diff, render.render_html_diff),
            (core.render_badge, render.render_badge),
            (core.canonical_json, _base.canonical_json),
            (core.EVENT_CLASSES, _base.EVENT_CLASSES),
            (core.CapabilityDenied, _base.CapabilityDenied),
            (core.BOUNDARY, render.BOUNDARY),
        ]
        for from_core, from_module in pairs:
            with self.subTest(name=getattr(from_module, "__name__", "constant")):
                self.assertIs(from_core, from_module)

    def test_hook_module_has_no_persistence_or_rendering_imports(self):
        path = os.path.join(ROOT, "capdiff", "normalization.py")
        tree = ast.parse(read_text(path))
        imports = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                imports.append(node.module)
        for forbidden in ("capdiff.ledger", "capdiff.render", "capdiff.cli",
                          "capdiff.model", "subprocess", "tempfile"):
            self.assertNotIn(forbidden, imports)

    def test_no_third_party_imports_in_the_package(self):
        allowed_stdlib = {
            "__future__", "argparse", "ast", "contextlib", "fcntl", "hashlib",
            "json", "os", "pathlib", "platform", "re", "runpy", "subprocess",
            "sys", "stat", "tempfile", "time", "unicodedata", "capdiff",
        }
        for name in sorted(os.listdir(os.path.join(ROOT, "capdiff"))):
            if not name.endswith(".py"):
                continue
            tree = ast.parse(read_text(os.path.join(ROOT, "capdiff", name)))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".")[0]
                        self.assertIn(top, allowed_stdlib, (name, top))
                elif isinstance(node, ast.ImportFrom) and node.module:
                    top = node.module.split(".")[0]
                    self.assertIn(top, allowed_stdlib, (name, top))

    def test_v1_monolith_is_preserved_as_reference(self):
        path = os.path.join(ROOT, "docs", "reference", "core_v1_monolith.py.txt")
        self.assertTrue(os.path.isfile(path))
        text = read_text(path)
        self.assertIn("def diff_receipts(", text)
        self.assertIn("def append_ledger(", text)
        self.assertIn("def normalize_event(", text)


if __name__ == "__main__":
    unittest.main()
