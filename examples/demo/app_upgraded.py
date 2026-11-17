"""Simulated dependency update that silently gained new powers.

Adds: a read outside the project root, a DNS lookup, and a subprocess spawn.
None of these are announced anywhere in the changelog.
"""
import os
import socket
import subprocess

here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, "input.txt"), "r", encoding="utf-8") as fh:
    data = fh.read()
mode = os.environ.get("APP_MODE", "default")

# NEW: read a host-level file outside the project root.
try:
    with open("/etc/hostname", "r", encoding="utf-8") as fh:
        host = fh.read().strip()
except OSError:
    host = "unknown"

# NEW: resolve an external hostname (DNS is a separate capability).
try:
    socket.getaddrinfo("example.com", 443)
except OSError:
    pass

# NEW: spawn a child process.
subprocess.run([os.environ.get("SHELL", "/bin/sh"), "-c", "true"], check=False)

with open(os.path.join(here, "output.txt"), "w", encoding="utf-8") as fh:
    fh.write(data.strip() + " / " + mode + " / " + host + "\n")
print("app_upgraded: ok")
