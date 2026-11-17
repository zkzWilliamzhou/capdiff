#!/bin/sh
# 60-second capdiff demo. Run from anywhere: sh examples/demo/run_demo.sh
set -u

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"
CAP="python3 -m capdiff --root $ROOT"

cd "$ROOT" || exit 1
printf 'hello\n' > examples/demo/input.txt
rm -rf .capdiff

echo "=== 1. record the benign version ==="
$CAP record before -- python3 examples/demo/app.py || exit 1

echo
echo "=== 2. record the 'upgraded' version ==="
$CAP record after -- python3 examples/demo/app_upgraded.py || exit 1

echo
echo "=== 3. diff (exit 3 means new capabilities were found) ==="
set +e
$CAP diff before after --html "$ROOT/report.html" --badge "$ROOT/badge.svg"
DIFF_RC=$?
set -e
echo "diff exit code: $DIFF_RC (expected 3)"

echo
echo "=== 4. CI gate fails until the exact set is approved ==="
set +e
$CAP gate --baseline before --candidate after
GATE_RC=$?
set -e
echo "gate exit code: $GATE_RC (expected 3)"

echo
echo "=== 5. a human signs the benign baseline ==="
$CAP approve before --yes --actor demo || exit 1

echo
echo "=== 6. enforced run of the benign program ==="
$CAP run --baseline before -- python3 examples/demo/app.py || exit 1

echo
echo "=== 7. enforced run of a credential-file read is refused (exit 4) ==="
set +e
$CAP run --baseline before -- python3 examples/demo/attack.py
ATTACK_RC=$?
set -e
echo "attack exit code: $ATTACK_RC (expected 4)"

echo
echo "=== 8. verify the chain, the sealed head and every receipt ==="
$CAP verify || exit 1

echo
echo "Artifacts: $ROOT/report.html  $ROOT/badge.svg"
echo "Done. Read SECURITY.md: capdiff is not a sandbox."
