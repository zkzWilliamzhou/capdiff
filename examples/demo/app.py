"""Benign baseline program: reads a local input, writes a local output."""
import os

here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, "input.txt"), "r", encoding="utf-8") as fh:
    data = fh.read()
mode = os.environ.get("APP_MODE", "default")
with open(os.path.join(here, "output.txt"), "w", encoding="utf-8") as fh:
    fh.write(data.strip() + " / " + mode + "\n")
print("app: ok")
