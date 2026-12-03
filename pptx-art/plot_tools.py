"""Chart for the tool-calling rounds: python plot_tools.py video/results_tools.png

Three panels, grouped by split (held-out / novel prompts):
  valid slides (tool rounds), slides ending with unfixed warnings (tool rounds),
  CLIP first sample (one-shot DSL round 2 vs tool rounds 3 and 4).
"""
import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

SURFACE, TEXT, TEXT2, GRID = "#0e0f14", "#efefef", "#9c9c9c", "#2a2c35"
SERIES = {"sft_r2": "#338ced", "tools_r3": "#e76624", "tools_r4": "#00a888"}  # categorical slots 1-3
LABELS = {"sft_r2": "One-shot shape language (round 2)", "tools_r3": "Tool calls, round 3",
          "tools_r4": "Tool calls, round 4"}
SPLITS = [("val", "held-out"), ("novel", "novel")]


def samples(tag):
    return [json.loads(l) for l in open(f"eval/{tag}/samples.jsonl")]


def rate(tag, split, f):
    s = [x for x in samples(tag) if x["split"] == split]
    return 100 * sum(1 for x in s if f(x)) / len(s)


def main():
    out = sys.argv[1]
    summ = {t: json.load(open(f"eval/{t}/summary.json")) for t in SERIES}
    panels = [
        ("Valid slides", "%", ["tools_r3", "tools_r4"], lambda t, sp: 100 * summ[t][sp]["valid_rate"]),
        ("Slides left with unfixed warnings", "%", ["tools_r3", "tools_r4"],
         lambda t, sp: rate(t, sp, lambda x: x["final_warnings"] > 0)),
        ("CLIP score, first sample", "", ["sft_r2", "tools_r3", "tools_r4"],
         lambda t, sp: summ[t][sp]["clip_first"]),
    ]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 15, "text.color": TEXT,
                         "axes.labelcolor": TEXT2, "xtick.color": TEXT2, "ytick.color": TEXT2})
    fig, axes = plt.subplots(1, 3, figsize=(19.2, 7.2), facecolor=SURFACE)
    for ax, (title, unit, tags, f) in zip(axes, panels):
        ax.set_facecolor(SURFACE)
        bw = 0.8 / len(tags)
        vals = []
        for i, t in enumerate(tags):
            xs = [j - 0.4 + bw * (i + 0.5) for j in range(len(SPLITS))]
            vs = [f(t, sp) for sp, _ in SPLITS]
            vals += vs
            bars = ax.bar(xs, vs, width=bw - 0.04, color=SERIES[t], label=LABELS[t], zorder=3)
            for b, v in zip(bars, vs):
                ax.text(b.get_x() + b.get_width() / 2, v + 0.5, f"{v:.0f}{unit}" if unit else f"{v:.1f}",
                        ha="center", va="bottom", fontsize=12, color=TEXT)
        ax.set_xticks(range(len(SPLITS)), [s[1] + " prompts" for s in SPLITS])
        ax.set_ylim(0, 105 if unit else max(vals) + 3)
        ax.set_title(title, color=TEXT, fontsize=18, pad=14, loc="left")
        ax.grid(axis="y", color=GRID, linewidth=1, zorder=0)
        for sp in ("top", "right", "left"):
            ax.spines[sp].set_visible(False)
        ax.spines["bottom"].set_color(GRID)
        ax.tick_params(axis="both", length=0)
    h, l = axes[2].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=3, frameon=False, fontsize=15, bbox_to_anchor=(0.5, 1.0))
    fig.text(0.01, 0.01, "24 held-out + 24 novel prompts, one sample each. Valid: renders, at least 3 shapes, "
             "no warnings left at the end. CLIP: ViT-B/16 prompt-image similarity.", color=TEXT2, fontsize=12)
    fig.tight_layout(rect=(0, 0.04, 1, 0.9))
    fig.savefig(out, dpi=100, facecolor=SURFACE)
    print(out)


if __name__ == "__main__":
    main()
