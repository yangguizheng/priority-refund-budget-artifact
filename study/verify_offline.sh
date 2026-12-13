#!/usr/bin/env bash
# Rebuild archived results in an automatically removed temporary workspace.
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
py=${PYTHON:-python3}
cxx=${CXX:-c++}
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/study" "$work/pilots"
cp -R "$src/." "$work/study/"
cp -R "$src/../pilots/o1" "$work/pilots/"
dst=$work/study
"$py" "$src/verification/check.py" > "$work/check.json"
cmp "$work/check.json" "$src/verification/report.json"
echo "Verified plans, cross-host digests, decisions and fault outcomes."
for machine in local linux; do
    folder="$dst/system"; if [ "$machine" = linux ]; then folder="$dst/system/linux"; fi
    cp "$src/system/protocol.md" "$src/system/summarize.py" "$folder/"
    "$py" "$folder/summarize.py" > "$work/log"
    for f in summary.csv per_run.csv; do cmp "$folder/$f" "$src${folder#"$dst"}/$f"; done
done
echo "Reaggregated both process logs."
"$cxx" -std=c++17 -O3 "$src/retrieval/ledger.cpp" -o "$work/ledger"
gzip -cd "$src/retrieval/workload.txt.gz" | "$work/ledger" | gzip -n -2 > "$dst/retrieval/measurements.csv.gz"
"$py" "$dst/retrieval/summarize.py" > "$work/log"
for f in summary.csv paired.csv overlap.csv panels.json; do cmp "$src/retrieval/$f" "$dst/retrieval/$f"; done
echo "Replayed all eight methods and matched paired summaries."
"$cxx" -std=c++17 -O3 "$src/theory/distances.cpp" -o "$work/distances"
"$work/distances" > "$dst/theory/distances.csv"
for f in static competing enumerate; do "$py" "$dst/theory/$f.py" > "$work/log"; done
for f in static.json competing.json enumeration.json distances.csv; do cmp "$src/theory/$f" "$dst/theory/$f"; done
"$py" "$dst/verification/check.py" > "$work/check.json"
cmp "$work/check.json" "$src/verification/report.json"
echo "Rechecked combinatorial tests and decompressed measurements."
"$py" "$dst/verification/pilots.py"
cmp "$src/verification/pilots.json" "$dst/verification/pilots.json"
if [ "$#" -gt 0 ]; then
    for script in paths cut_audit transfer; do "$py" "$dst/retrieval/$script.py" "$1" > "$work/log"; done
    for f in contact_windows.csv contact_summary.json cut_summary.json cut_details.csv transfer.csv transfer.json; do
        cmp "$src/retrieval/$f" "$dst/retrieval/$f"
    done
    echo "Reproduced the 41-device results with the supplied contact input."
else
    echo "41-device simulation skipped. Supply the directory containing contact.csv.zip to regenerate it."
fi
echo "All selected checks passed."
