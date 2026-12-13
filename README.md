# Reclaiming Duplicate Charges in Distributed Agent Retrieval

Reproduction artifact for the manuscript *"Reclaiming Duplicate Charges in Distributed Agent Retrieval: Priority-based refunds, path criteria, and utility boundaries under intermittent connectivity."*

## Overview

This repository provides the formal verification scripts, exhaustive combinatorial checks, temporal contact path analyzers, fixed-list retrieval replay simulator, 32-site message-budgeted C++17 grid simulator, multi-round language-model trajectory scorer, durable SQLite gateway implementations, and vector figure generation scripts underlying all theorems, tables, and figures in the manuscript.

## Repository Layout

```text
.
├── study/
│   ├── theory/          # Exhaustive static/temporal enumeration, 5-site distance lag (C++17), competing-document counterexample
│   ├── retrieval/       # 41-device Haggle path & minimum-cut analysis, BEIR SciFact/NFCorpus fixed-list replay (C++17)
│   ├── system/          # Single-host durable SQLite WAL gateway harness, fault injections, Darwin/Linux raw logs
│   ├── verification/    # Z3 SMT safety checks and finite-state symmetry-reduced model traversal
│   └── verify_offline.sh
├── supplement/
│   ├── adaptive/        # Online rolling-window DP partition fitting vs. balanced buckets
│   ├── network/         # 32-site overlap/connectivity/payload-cap C++17 simulator and paired bootstrap summaries
│   ├── closed/          # Multi-round HotpotQA feedback retrieval policy engine, scoring, and archived model outputs
│   ├── systems/         # Concurrent 32-site two-host SQLite gateway driver, bit-packed wire codec, and fault runner
│   ├── checks/          # Archived verification logs and SHA-256 manifests
│   ├── verify.py        # End-to-end offline verifier for supplement experiments
│   └── tables.py        # LaTeX table generator from verified CSV summaries
├── figures_src/
│   ├── relay.tex        # Standalone LaTeX/TikZ source for Figure 1 (multi-hop protocol execution)
│   └── draw_figures.py  # Vector PDF generator for Figures 2-5 from archived CSV outputs
├── requirements.txt
├── LICENSE
└── SHA256SUMS.txt
```

## Requirements

- **Python**: 3.10+ (tested on Python 3.12 with `numpy >= 1.26`, `matplotlib >= 3.8`)
- **C++ compiler**: C++17 (`g++` or `clang++`) for rebuilding `study/theory/distances.cpp`, `study/retrieval/ledger.cpp`, and `supplement/network/grid.cpp`
- **Optional**: `z3-solver` (for re-running SMT checks), `pyarrow` (for re-parsing raw HotpotQA Parquet), and `pdflatex` with TikZ (for recompiling `figures_src/relay.tex`)

Install Python dependencies:

```bash
pip install -r requirements.txt
```

## Quick Offline Verification

All archived experimental logs, paired bootstrap intervals, partition statistics, and gateway execution replays can be verified offline without downloading external datasets or running GPU inference:

```bash
# 1. Verify archive integrity
shasum -a 256 -c SHA256SUMS.txt

# 2. Verify theory, retrieval summaries, and single-host gateway logs
bash study/verify_offline.sh

# 3. Verify rolling-window DP, 32-site payload grid, model trajectory scoring, and 32-site concurrent gateway logs
python3 -B supplement/verify.py
```

## Reproducing Manuscript Figures

Regenerate Figures 2–5 as publication-grade vector PDFs from the archived CSV summaries:

```bash
python3 -B figures_src/draw_figures.py --out figures_out
```

Recompile Figure 1 (`relay.pdf`) from standalone TikZ:

```bash
cd figures_src && pdflatex relay.tex
```

## Full Replay with External Datasets

External datasets and pretrained model weights are not redistributed in this repository; their exact sources and SHA-256 digests are verified automatically before processing:

1. **Haggle proximity contact trace** ([Netzschleuder](https://networks.skewed.de/net/contact), CRAWDAD `cambridge/haggle`, experiment 3)
2. **BEIR SciFact & NFCorpus** ([BEIR repository](https://github.com/beir-cellar/beir))
3. **HotpotQA distractor dev split** ([Hugging Face revision `1908d6af`](https://huggingface.co/datasets/hotpotqa/hotpot_qa/tree/1908d6afbbead072334abe2965f91bd2709910ab/distractor), CC BY-SA 4.0)
4. **Language models** (for optional GPU re-inference): `Qwen/Qwen3-4B-Instruct-2507` and `Qwen/Qwen2.5-7B-Instruct` (weight digests in `supplement/closed/model4.sha256` and `model7.sha256`)

To download Haggle and HotpotQA and re-execute the C++17 grid, partition DP, and schedule replay end to end:

```bash
mkdir -p inputs qa
curl -fL --retry 3 https://networks.skewed.de/net/contact/files/contact.csv.zip -o inputs/contact.csv.zip
curl -fL --retry 3 'https://huggingface.co/datasets/hotpotqa/hotpot_qa/resolve/1908d6afbbead072334abe2965f91bd2709910ab/distractor/validation-00000-of-00001.parquet?download=true' -o qa/hotpot.parquet
python3 -B supplement/verify.py --grid --inputs inputs --qa qa
```

## Re-running the Concurrent 32-Site Gateway Harness

To run 32 concurrent single-writer SQLite WAL gateway processes locally (including injected pre-/post-commit crashes and deferred/dropped snapshots):

```bash
python3 -B supplement/systems/drive.py rerun/raw
python3 -B supplement/systems/check.py rerun/raw
```

To split 16 gateways across a second host over SSH, set `O1_REMOTE` to a non-interactive SSH command launching `supplement/systems/node.py` on the remote host before running `drive.py`.

## License

Source code in this repository is released under the MIT License (see [LICENSE](LICENSE)). Derived dataset labels and references remain subject to their respective upstream licenses.
