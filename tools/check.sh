#!/bin/sh
# Every check CI runs: tools/check.sh
set -eu
cd "$(dirname "$0")/.."

echo "== Unit tests"
blood test
echo "== Lint"
blood lint
echo "== Build"
blood build curlew.main --opt s -o ./curlew
echo "== End-to-end tests"
python3 tests/e2e.py ./curlew Commands & commands=$!
python3 tests/https.py ./curlew & https=$!
python3 tests/e2e.py ./curlew Window
wait $commands
wait $https
echo "== Size budget"
size=$(wc -c < ./curlew)
echo "$size bytes, at most 6000000"
test "$size" -le 6000000
