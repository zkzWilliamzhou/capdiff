"""Freeze v1 behavior into tests/golden/.

Run ONCE, against the v1 monolith, before the architecture refactor. The
characterization suite then compares post-refactor output byte-for-byte against
these files. Do not re-run this script after refactoring: that would erase the
evidence that behavior was preserved.
"""
from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from capdiff import core  # noqa: E402

GOLDEN = os.path.join(ROOT, "tests", "golden")

BASE = [
    "env:exposure:392e2b11e2a7493e",
    "file:read:$ROOT/examples/demo/input.txt",
    "file:write:$ROOT/examples/demo/output.txt",
    "fs:listdir:$ROOT/examples/demo",
]
ESCALATED = BASE + [
    "net:dns:example.com:443",
    "proc:argv:f1aaab0cd18d8e47",
    "proc:exec:sh",
    "file:read:$ABS/etc/hostname",
]


def receipt(label, caps, confidence="high", native=False):
    return {
        "schema_version": core.SCHEMA_VERSION,
        "normalizer_version": core.NORMALIZER_VERSION,
        "label": label,
        "interpreter": "3.10.12",
        "platform": "Linux-6.1-x86_64",
        "capabilities": sorted(caps),
        "capability_digest": core.capability_digest(caps),
        "confidence": confidence,
        "native_code_detected": native,
        "notes": [],
        "policy": {"allow_native": False},
    }


def main():
    os.makedirs(GOLDEN, exist_ok=True)
    old, new = receipt("before", BASE), receipt("after", ESCALATED)
    result = core.diff_receipts(old, new)
    artifacts = {
        "canonical_json.txt": core.canonical_json(old),
        "digest_base.txt": core.capability_digest(BASE),
        "digest_escalated.txt": core.capability_digest(ESCALATED),
        "severity_table.txt": "\n".join("%s %s" % (c, core.severity(c)) for c in ESCALATED),
        "diff_json.txt": core.canonical_json(result),
        "diff_text.txt": core.render_text_diff(result),
        "diff_html.txt": core.render_html_diff(result),
        "badge.svg": core.render_badge(result),
        "badge_clean.svg": core.render_badge(core.diff_receipts(old, old)),
        "paths.txt": "\n".join(
            "%s -> %s" % (repr(p), core.normalize_path(p, "/proj/root", "/home/alice"))
            for p in [
                "data.txt", "./data.txt", "a/../b.txt", "/proj/root/x/y.py",
                "/home/alice/.ssh/id_rsa", "/etc/passwd", "C:\\tmp\\a.txt",
                "caf\u00e9/\u00e9.txt", "cafe\u0301/\u00e9.txt", "", 3, b"/tmp/x",
            ]
        ),
        "event_normalization.txt": "\n".join(
            "%s|%s" % (name, core.canonical_json(core.normalize_event(*spec, {
                "root": "/proj/root", "home": "/home/alice",
                "ignore": core.build_ignore_prefixes("/proj/root", "/pkg/capdiff"),
            })))
            for name, spec in [
                ("open_read", ("open", ("/proj/root/a.txt", "r", 0))),
                ("open_write", ("open", ("/proj/root/a.txt", "w", 1))),
                ("open_bytes", ("open", (b"/etc/passwd", "r", 0))),
                ("open_fd", ("open", (3, "r", 0))),
                ("connect", ("socket.connect", (None, ("api.example", 443)))),
                ("dns", ("socket.getaddrinfo", ("example.com", 443, 0, 0, 0))),
                ("popen", ("subprocess.Popen", ("/bin/sh", ["/bin/sh", "-c", "true"], None, None))),
                ("system", ("os.system", ("echo hi",))),
                ("import_thirdparty", ("import", ("requests", "/site/requests/__init__.py", None, None, None))),
                ("import_native", ("import", ("ctypes", "/usr/lib/_ctypes.so", None, None, None))),
                ("unknown", ("some.future.event", (1, 2))),
            ]
        ),
    }
    for name, text in artifacts.items():
        with open(os.path.join(GOLDEN, name), "w", encoding="utf-8") as handle:
            handle.write(text)
    print("froze %d golden artifacts into %s" % (len(artifacts), GOLDEN))


if __name__ == "__main__":
    main()
