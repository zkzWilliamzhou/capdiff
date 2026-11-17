# Contributing

## Run the tests

```console
python3 -m unittest discover -s tests -v
```

No pytest, no third-party packages. The suite includes end-to-end CLI tests
that spawn real child interpreters, randomized fuzz cases, and byte-for-byte
characterization tests.

## The behavior contract

`tests/golden/` was frozen by `scripts/freeze_golden.py` against the v1
monolith. `tests/test_characterization.py` recomputes every artifact and
compares it byte-for-byte. If you change normalization, rendering, digest or
diff output, that suite fails. That is deliberate.

Do not re-run `scripts/freeze_golden.py` just to make a failure go away. If an
output must change, then:

1. bump `NORMALIZER_VERSION` in `capdiff/_base.py`,
2. document the migration in `CHANGELOG.md`,
3. re-freeze once,
4. explain in the PR why old approvals must be invalidated.

`scripts/split_core.py` is a one-time historical tool. Do not run it again; it
would overwrite the module layout.

## Adding an audit event

1. Add it to `EVENT_CLASSES` in `capdiff/_base.py` with the correct timing
   (`pre` only if CPython raises it before the operation).
2. Add a branch in `capdiff/normalization.py`. The hook must never perform I/O,
   call `os.fspath` on an untrusted object, or call `str()`/`repr()` on an
   untrusted object.
3. Add a case to `EVENT_CASES` in `freeze_golden.py` and
   `test_characterization.py`, then re-freeze with a version bump.
4. Add a unit test in `tests/test_normalizer.py` and a negative test in
   `tests/test_security.py`.

## Rules

- Standard library only. No new dependency without a strong reason.
- Never claim capdiff sandboxes anything. See `SECURITY.md`.
- Never write environment values, argv contents, or secrets into a receipt.
- Every user-facing failure needs a distinct exit code and a sentence a CI
  reader can act on.
- Prose follows the anti-slop rules in `skills/stop-slop/SKILL.md`: no
  throat-clearing openers, no binary contrasts, no adverb piles, no vague
  significance claims.

## Reporting bugs

Include the CPython version, the operating system, the exact command, the
receipt (`capdiff show LABEL --json`), and the exit code. Do not paste secrets.
