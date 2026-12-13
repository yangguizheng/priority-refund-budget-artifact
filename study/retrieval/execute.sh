#!/bin/bash
set -euo pipefail
dir=${1:?Pass directory containing the hashed files}
py=${PYTHON:-python3}
c=${CXX:-c++}
t=$(mktemp -d)
trap 'rm -rf "$t"' EXIT
"$c" -O3 -std=c++17 ledger.cpp -o "$t/ledger"
"$py" -B schedules.py "$dir" | "$t/ledger" | gzip -n -2 > "$t/results.csv.gz"
mv "$t/results.csv.gz" measurements.csv.gz
