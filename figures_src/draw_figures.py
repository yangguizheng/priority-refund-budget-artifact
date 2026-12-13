"""Generate all four quantitative manuscript figures (Figures 2-5) from archived CSV outputs.

Run from the repository root:
    python3 -B figures_src/draw_figures.py
Outputs vector PDFs to figures_out/ (override via --out <dir>).
"""
import argparse
import csv
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Rectangle

REPO_ROOT = Path(__file__).resolve().parent.parent

NAVY = "#1B365D"
TEAL = "#0F766E"
CRIMSON = "#B91C1C"
AMBER = "#D97706"
SLATE = "#475569"
GRID = "#E2E8F0"
BORDER = "#334155"

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["DejaVu Serif", "Times New Roman", "Computer Modern Roman"],
    "mathtext.fontset": "stix",
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.6,
    "ytick.labelsize": 8.6,
    "legend.fontsize": 8.3,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": BORDER,
    "axes.linewidth": 0.85,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linestyle": "-",
    "grid.linewidth": 0.65,
    "axes.axisbelow": True,
    "xtick.direction": "out",
    "ytick.direction": "out",
    "xtick.major.size": 3.2,
    "ytick.major.size": 3.2,
    "xtick.color": "#1E293B",
    "ytick.color": "#1E293B",
    "text.color": "#0F172A",
    "axes.labelcolor": "#0F172A",
    "pdf.fonttype": 42,
})


def read_csv(rel_path: Path):
    with rel_path.open() as f:
        return list(csv.DictReader(f))


def save_fig(fig, out_dir: Path, name: str):
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / f"{name}.pdf"
    fig.savefig(p, bbox_inches="tight", pad_inches=0.05,
                metadata={"CreationDate": None, "ModDate": None})
    plt.close(fig)


def make_fig2_paths(root: Path, out_dir: Path):
    rows_b = [
        (1,  1, 14778, 53101, 4.24),
        (3,  2,  8352, 19858, 5.15),
        (7,  3,  4409,  7495, 5.75),
        (15, 4,  1852,  2651, 5.96),
        (31, 5,   564,   691, 6.15),
        (41, 6,     0,     0, np.nan),
    ]
    tot = 142427.0
    pos = np.arange(len(rows_b))
    missed = np.array([100.0 * r[2] / tot for r in rows_b])
    late = np.array([100.0 * r[3] / tot for r in rows_b])
    total_aff = missed + late
    lags = np.array([r[4] for r in rows_b])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 3.65),
                                   gridspec_kw={"width_ratios": [1.18, 1.0], "wspace": 0.34})

    w = 0.56
    ax1.bar(pos, missed, width=w, color=CRIMSON, edgecolor="#7F1D1D", linewidth=0.7,
            label="Missed deadline", zorder=3)
    ax1.bar(pos, late, width=w, bottom=missed, color=NAVY, edgecolor="#0F172A", linewidth=0.7,
            label="Delayed arrival", zorder=3)

    for i, (m, t) in enumerate(zip(missed, total_aff)):
        lbl = f"{t:.1f}%" if t >= 0.05 else "0.0%"
        ax1.text(i, t + 1.0, lbl, ha="center", va="bottom", fontsize=8.0, fontweight="bold", color=NAVY)
        if m >= 4.0:
            ax1.text(i, m / 2.0, f"{m:.1f}%", ha="center", va="center", fontsize=7.4, fontweight="bold", color="white")

    ax1.set_xticks(pos)
    ax1.set_xticklabels([f"{r[0]}\n({r[1]} bit{'s' if r[1] > 1 else ''})" for r in rows_b])
    ax1.set_xlabel("Full-width balanced buckets (per-record field)")
    ax1.set_ylabel("Pairs reachable with $\\mathsf{M}$ (%)")
    ax1.set_ylim(0, 56.5)
    ax1.set_yticks([0, 10, 20, 30, 40, 50])
    ax1.grid(axis="x", visible=False)
    ax1.set_title("(a) Propagation loss and delay across bit widths", loc="left", color=NAVY, pad=9)

    ax1r = ax1.twinx()
    ax1r.spines["top"].set_visible(False)
    ax1r.spines["left"].set_visible(False)
    ax1r.spines["right"].set_color(TEAL)
    ax1r.spines["right"].set_linewidth(0.85)
    valid = ~np.isnan(lags)
    ax1r.plot(pos[valid], lags[valid], color=TEAL, linewidth=1.7, marker="D", markersize=5.2,
              markerfacecolor=TEAL, markeredgecolor="white", markeredgewidth=0.8,
              label="Mean lag (late pairs)", zorder=5)
    ax1r.set_ylabel("Mean lag of late pairs (10-min rounds)", color=TEAL, labelpad=6)
    ax1r.tick_params(axis="y", colors=TEAL, direction="out", length=3.2)
    ax1r.set_ylim(3.5, 7.2)
    ax1r.set_yticks([4.0, 4.5, 5.0, 5.5, 6.0, 6.5, 7.0])
    ax1r.grid(False)

    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax1r.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, frameon=True, facecolor="white", edgecolor="#CBD5E1",
               framealpha=0.95, loc="upper right", fontsize=7.9, borderpad=0.45)

    rows = read_csv(root / "study/retrieval/cut_details.csv")
    d_final = np.array([int(z["min_k"]) for z in rows if z["target"] == "final"])
    d_pref = np.array([int(z["min_k"]) for z in rows if z["target"] == "prefix"])
    xs = np.arange(0, 42)
    y_final = np.array([(d_final <= x).mean() * 100.0 for x in xs])
    y_pref = np.array([(d_pref <= x).mean() * 100.0 for x in xs])

    ax2.fill_between(xs, 0, y_final, step="post", color=TEAL, alpha=0.10, zorder=2)
    ax2.step(xs, y_final, where="post", color=TEAL, linewidth=2.0, label="Deadline (round 36)", zorder=4)
    ax2.step(xs, y_pref, where="post", color=NAVY, linewidth=1.9, linestyle="--",
             label="Every prefix (rounds 1\u201336)", zorder=4)

    ax2.axhline(50, color=SLATE, linestyle=":", linewidth=0.9, zorder=2)
    for med_x, col, tx, ty, txt in [
        (10, TEAL, 2.2, 68, "Median: 10\n(4 bits)"),
        (23, NAVY, 26.5, 30, "Median: 23\n(5 bits)"),
    ]:
        med_y = (d_final <= med_x).mean() * 100.0 if col == TEAL else (d_pref <= med_x).mean() * 100.0
        ax2.plot([med_x, med_x], [0, med_y], color=col, linestyle=":", linewidth=0.9, zorder=3)
        ax2.scatter([med_x], [med_y], color=col, edgecolor="white", linewidth=0.9, s=46, zorder=6)
        ax2.annotate(txt, xy=(med_x, med_y), xytext=(tx, ty), fontsize=7.9, fontweight="bold", color=col,
                     arrowprops=dict(arrowstyle="->", color=col, lw=0.85, shrinkA=0, shrinkB=4))

    ax2.scatter([21], [100], color=TEAL, edgecolor="white", linewidth=0.8, s=36, zorder=6)
    ax2.scatter([35], [100], color=NAVY, edgecolor="white", linewidth=0.8, s=36, zorder=6)
    ax2.text(21, 93.5, "Max 21", ha="center", va="top", fontsize=7.6, color=TEAL)
    ax2.text(35, 93.5, "Max 35", ha="center", va="top", fontsize=7.6, color=NAVY)

    ax2.set_xlim(0.5, 41.5)
    ax2.set_xticks([1, 10, 20, 30, 41])
    ax2.set_ylim(-2, 107)
    ax2.set_yticks([0, 20, 40, 50, 60, 80, 100])
    ax2.set_xlabel("Maximum buckets allowed ($k$)")
    ax2.set_ylabel("Panels matched exactly (%)")
    ax2.set_title("(b) Optimal greedy partitions (352 panels)", loc="left", color=NAVY, pad=9)
    ax2.legend(frameon=True, facecolor="white", edgecolor="#CBD5E1", framealpha=0.95,
               loc="lower right", fontsize=8.0, borderpad=0.45)

    save_fig(fig, out_dir, "paths")


def make_fig3_quota(root: Path, out_dir: Path):
    p = {(x["dataset"], x["network"], int(x["q"]), x["versus"], x["metric"]): x
         for x in read_csv(root / "study/retrieval/paired.csv")}
    qs = [3, 6, 10, 18, 30]
    xs = np.arange(len(qs))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.0, 3.45), sharey=True, gridspec_kw={"wspace": 0.14})

    specs = [
        (ax1, "contact", "(a) Contact opportunities (monotonic decay)"),
        (ax2, "ring", "(b) Reshuffled ring (inverted-U peak)"),
    ]
    for ax, net, title in specs:
        ax.axhline(0, color=SLATE, linestyle="--", linewidth=0.85, zorder=2)
        if net == "ring":
            ax.axvspan(1.65, 2.35, color=AMBER, alpha=0.10, zorder=1)
        for col, marker, d, lbl, dx in [
            (NAVY, "o", "scifact", "SciFact (300 queries)", -0.06),
            (CRIMSON, "s", "nfcorpus", "NFCorpus (323 queries)", 0.06),
        ]:
            data = [p[d, net, q, "threshold", "util"] for q in qs]
            y = np.array([float(z["difference"]) for z in data])
            lo = np.array([float(z["lo"]) for z in data])
            hi = np.array([float(z["hi"]) for z in data])
            ax.fill_between(xs + dx, lo, hi, color=col, alpha=0.10, zorder=2)
            ax.errorbar(xs + dx, y, yerr=[y - lo, hi - y], color=col, linewidth=1.7,
                        marker=marker, markersize=5.6, markerfacecolor=col,
                        markeredgecolor="white", markeredgewidth=0.75,
                        capsize=3.0, elinewidth=1.1, label=lbl, zorder=4)
            if net == "contact":
                if d == "scifact":
                    ax.text(0 - 0.06, y[0] + 0.16, f"+{y[0]:.2f}", ha="center", va="bottom", fontsize=7.8, fontweight="bold", color=col)
                    ax.text(2 - 0.06, y[2] + 0.12, f"+{y[2]:.2f}", ha="center", va="bottom", fontsize=7.6, color=col)
                else:
                    ax.text(0 + 0.06, y[0] - 0.18, f"+{y[0]:.2f}", ha="center", va="top", fontsize=7.8, fontweight="bold", color=col)
                    ax.text(2 + 0.06, y[2] - 0.15, f"+{y[2]:.2f}", ha="center", va="top", fontsize=7.6, color=col)
            else:
                if d == "scifact":
                    ax.text(2 - 0.06, hi[2] + 0.05, f"+{y[2]:.2f}", ha="center", va="bottom", fontsize=8.0, fontweight="bold", color=col)
                    ax.text(0 - 0.06, lo[0] - 0.06, f"+{y[0]:.2f}", ha="center", va="top", fontsize=7.5, color=col)
                else:
                    ax.text(2 + 0.34, y[2] - 0.14, f"+{y[2]:.2f}", ha="left", va="center", fontsize=8.0, fontweight="bold", color=col)
                    ax.text(0 + 0.06, hi[0] + 0.05, f"+{y[0]:.2f}", ha="center", va="bottom", fontsize=7.5, color=col)

        ax.set_xticks(xs)
        ax.set_xticklabels([str(q) for q in qs])
        ax.set_xlim(-0.42, 4.42)
        ax.set_ylim(-0.14, 1.56)
        ax.set_yticks([0.0, 0.3, 0.6, 0.9, 1.2, 1.5])
        ax.set_xlabel("Local quota per gateway ($q$)")
        ax.set_title(title, loc="left", color=NAVY, pad=8)

    ax1.set_ylabel("Utilization gain: $\\mathsf{M} - \\mathsf{T}$ (pp)")
    ax1.annotate("Tightest credit\nstarvation", xy=(0.06, 1.09), xytext=(0.68, 1.30),
                 fontsize=7.7, color=SLATE,
                 arrowprops=dict(arrowstyle="->", color=SLATE, lw=0.8))
    ax1.legend(frameon=True, facecolor="white", edgecolor="#CBD5E1", framealpha=0.95,
               loc="upper right", fontsize=8.0, borderpad=0.45)

    ax2.text(2.0, 0.07, "Multi-round\nrelay peak", ha="center", va="bottom", fontsize=7.7, color=AMBER, fontweight="bold")
    ax2.annotate("Full list covered\n(gap vanishes)", xy=(4.0, 0.04), xytext=(3.15, 0.68),
                 fontsize=7.7, color=SLATE, ha="center",
                 arrowprops=dict(arrowstyle="->", color=SLATE, lw=0.8))

    save_fig(fig, out_dir, "quota")


def make_fig4_grid(root: Path, out_dir: Path):
    cells = {
        (int(a["cap"]), int(a["shared_pct"]), int(a["topology"][1:])): float(a["util_pct_delta"])
        for a in read_csv(root / "supplement/network/cell_pairs.csv")
        if a["n"] == "32" and a["comparator"] == "threshold" and a["topology"].startswith("p")
    }
    levels = [0, 25, 50, 75, 100]
    cmap = LinearSegmentedColormap.from_list("pub_navy", ["#F8FAFC", "#D5E5F2", "#7FB1D3", "#2A6B96", "#1B365D"])

    fig, axs = plt.subplots(1, 3, figsize=(10.2, 3.35), sharey=True,
                            gridspec_kw={"wspace": 0.12, "right": 0.90})
    cbar_ax = fig.add_axes([0.918, 0.16, 0.017, 0.69])

    panels = [
        (0,   "(a) Full snapshots", "grid mean +4.68 pp", (3, 3)),
        (512, "(b) 512-byte cap",  "grid mean +4.67 pp", (3, 3)),
        (128, "(c) 128-byte cap",  "grid mean +3.02 pp", (4, 3)),
    ]
    im = None
    for ax, (cap, title, sub, (px, py)) in zip(axs, panels):
        mat = np.array([[cells[cap, o, prob] for prob in levels] for o in levels])
        im = ax.imshow(mat, origin="lower", cmap=cmap, vmin=0.0, vmax=18.0, aspect="equal")
        ax.set_title(f"{title}\n", loc="left", color=NAVY, pad=4, fontsize=10.0)
        ax.text(0.0, 1.02, sub, transform=ax.transAxes, ha="left", va="bottom", fontsize=8.1, color=SLATE, style="italic")

        for x in np.arange(-0.5, 5.0, 1.0):
            ax.axvline(x, color="white", linewidth=1.0)
            ax.axhline(x, color="white", linewidth=1.0)

        for y_idx in range(5):
            for x_idx in range(5):
                u = mat[y_idx, x_idx]
                txt_col = "white" if u >= 9.0 else "#0F172A"
                fw = "bold" if (x_idx, y_idx) == (px, py) or u >= 13.0 else "normal"
                ax.text(x_idx, y_idx, f"{u:.1f}", ha="center", va="center", color=txt_col, fontsize=8.3, fontweight=fw)

        ax.add_patch(Rectangle((px - 0.48, py - 0.48), 0.96, 0.96, fill=False,
                               edgecolor=AMBER, linewidth=2.1, zorder=6))

        ax.set_xticks(range(5))
        ax.set_xticklabels(levels)
        ax.set_yticks(range(5))
        ax.set_yticklabels(levels)
        ax.grid(False)
        for sp in ax.spines.values():
            sp.set_visible(True)
            sp.set_color(BORDER)
            sp.set_linewidth(0.75)

    axs[0].set_ylabel("Shared document IDs $s$ (%)")
    fig.text(0.49, 0.01, "Expected ring edge retention probability $p$ (%)   [amber outline marks cell peak]",
             ha="center", va="bottom", fontsize=9.2, color="#0F172A")

    cbar = fig.colorbar(im, cax=cbar_ax)
    cbar.set_label("Utilization gain: $\\mathsf{M} - \\mathsf{T}$ (pp)", fontsize=8.8, color="#0F172A", labelpad=6)
    cbar.set_ticks([0, 3, 6, 9, 12, 15, 18])
    cbar.outline.set_edgecolor(BORDER)
    cbar.outline.set_linewidth(0.75)

    save_fig(fig, out_dir, "fig_grid")


def make_fig5_retrieval(root: Path, out_dir: Path):
    pairs = {
        (a["net"], a["model"], a["metric"]): a
        for a in read_csv(root / "supplement/closed/pairs.csv")
        if a["comparator"] == "threshold"
    }
    metrics = [
        ("util", "Budget use"),
        ("support_both", "Both support pages"),
        ("joint", "Joint pass"),
        ("em", "Answer EM"),
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 3.45), sharey=True, gridspec_kw={"wspace": 0.14})

    for ax, net, title in [
        (ax1, "ring", "(a) Reshuffled rings ($n = 256$ questions)"),
        (ax2, "contact", "(b) Contact replay ($n = 256$ questions)"),
    ]:
        ax.axhspan(1.5, 3.55, color="#F1F5F9", alpha=0.85, zorder=0)
        ax.axhspan(-0.55, 1.5, color="#FFF7ED", alpha=0.55, zorder=0)
        ax.axhline(1.5, color="#94A3B8", linestyle="--", linewidth=0.8, zorder=1)
        ax.axvline(0.0, color=BORDER, linestyle="-", linewidth=1.05, zorder=2)

        ax.grid(axis="x", color="#CBD5E1", linewidth=0.6, linestyle=":")
        ax.grid(axis="y", visible=False)

        for model, marker, dy, col, lbl in [
            ("4", "o",  0.15, NAVY, "Qwen3-4B-Instruct"),
            ("7", "s", -0.15, CRIMSON, "Qwen2.5-7B-Instruct"),
        ]:
            for j, (m_key, _) in enumerate(metrics):
                y_val = 3 - j + dy
                x, lo, hi = [100.0 * float(pairs[net, model, m_key][k]) for k in ("delta", "lower", "upper")]
                ax.errorbar(x, y_val, xerr=[[x - lo], [hi - x]], color=col, linewidth=1.55,
                            marker=marker, markersize=5.6, markerfacecolor=col,
                            markeredgecolor="white", markeredgewidth=0.75,
                            capsize=3.0, elinewidth=1.2, label=(lbl if j == 0 else None), zorder=4)
                txt = f"{x:+.1f}" if abs(x) >= 0.05 else "0.0"
                x_pos = hi + 0.32 if net == "ring" else max(hi, 0.0) + 0.35
                ax.text(x_pos, y_val, txt, va="center", ha="left", fontsize=7.8, fontweight="bold", color=col, zorder=5)

        ax.set_ylim(-0.55, 3.55)
        ax.set_yticks([0, 1, 2, 3])
        ax.set_yticklabels([m[1] for m in reversed(metrics)])
        ax.set_title(title, loc="left", color=NAVY, pad=8)
        ax.set_xlabel("Paired difference: $\\mathsf{M} - \\mathsf{T}$ (percentage points)")

    ax1.set_xlim(-4.2, 13.6)
    ax1.set_xticks([-4, -2, 0, 2, 4, 6, 8, 10, 12])
    ax2.set_xlim(-4.2, 6.2)
    ax2.set_xticks([-4, -2, 0, 2, 4, 6])

    ax2.text(5.95, 3.32, "Retrieval layer", ha="right", va="top", fontsize=7.7, style="italic", color=SLATE)
    ax2.text(5.95, 1.32, "Answer layer", ha="right", va="top", fontsize=7.7, style="italic", color=AMBER)

    ax1.legend(frameon=True, facecolor="white", edgecolor="#CBD5E1", framealpha=0.95,
               loc="lower right", fontsize=8.0, borderpad=0.45)

    save_fig(fig, out_dir, "fig_retrieval")


def main():
    parser = argparse.ArgumentParser(description="Regenerate quantitative figures for O1.")
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help="Repository root containing study/ and supplement/")
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "figures_out", help="Output directory for PDF figures")
    args = parser.parse_args()
    make_fig2_paths(args.root, args.out)
    make_fig3_quota(args.root, args.out)
    make_fig4_grid(args.root, args.out)
    make_fig5_retrieval(args.root, args.out)
    print(f"Wrote paths.pdf, quota.pdf, fig_grid.pdf, fig_retrieval.pdf to {args.out}")


if __name__ == "__main__":
    main()
