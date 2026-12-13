#!/bin/sh
set -eu
D=${1:?Supply an empty or cached input directory}
mkdir -p "$D"
cd "$D"
fetch() { if [ ! -f "$1" ]; then curl --fail --location --retry 3 "$2" -o "$1.part" && mv "$1.part" "$1"; fi; }
for name in scifact nfcorpus; do
    fetch "$name.zip" "https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/$name.zip"
done
root="https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
fetch model.onnx "$root/onnx/model.onnx?download=true"
fetch tokenizer.json "$root/tokenizer.json?download=true"
fetch contact.csv.zip https://networks.skewed.de/net/contact/files/contact.csv.zip
