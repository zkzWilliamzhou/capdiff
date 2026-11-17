"""Simulated prompt-injection payload: tries to read a credential file.

capdiff's in-hook denial aborts the open() before the file is read, but this is
defense in depth only. It is NOT a sandbox. See SECURITY.md.
"""
import os

target = os.path.join(os.path.expanduser("~"), ".ssh", "id_rsa")
try:
    with open(target, "rb") as fh:
        print("LEAKED", len(fh.read()))
except OSError as exc:
    print("blocked:", type(exc).__name__)
