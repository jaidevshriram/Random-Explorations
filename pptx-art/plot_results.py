"""Bar chart of eval summaries: python plot_results.py out.png base:"Qwen3-0.6B (prompted)" sft_e1:"Fine-tuned, round 1" ...

Reads eval/<tag>/summary.json. Three panels (valid rate, CLIP first sample,
CLIP best-of-n), grouped by split (held-out / novel prompts), one bar per model.
"""
import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

SURFACE, TEXT, TEXT2, GRID = "#0e0f14", "#efefef", "#9c9c9c", "#2a2c35"
SERIES = ["#338ced", "#e76624", "#00a888", "#d28e05"]   # dark-mode categorical slots 1-4
REF = "#6b6f7b"                                          # ground-truth reference: neutral, not a series hue


def main():
    out, specs = sys.argv[1], sys.argv[2:]
    models = []
    for s in specs:
        tag, label = s.split(":", 1)
        models.append((tag, label, json.load(open(f"eval/{tag}/summary.json"))))
    panels = [("valid_rate", "Slides with zero errors", lambda v: 100 * v, "%"),
              ("clip_first", "CLIP score, first sample", lambda v: v, ""),
              ("clip_best_of_n", "CLIP score, best of n samples", lambda v: v, "")]
    splits = [("val", "held-out prompts"), ("novel", "novel prompts")]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 15, "text.color": TEXT,
                         "axes.labelcolor": TEXT2, "xtick.color": TEXT2, "ytick.color": TEXT2})
    fig, axes = plt.subplots(1, 3, figsize=(19.2, 7.2), facecolor=SURFACE)
    k = 0
    colors = {}
    for tag, label, _ in models:
        if tag == "reference":
            colors[tag] = REF
        else:
            colors[tag] = SERIES[k]
            k += 1
    for ax, (key, title, f, unit) in zip(axes, panels):
        ax.set_facecolor(SURFACE)
        n = len(models)
        bw = 0.8 / n
        vals_all = []
        for i, (tag, label, summ) in enumerate(models):
            xs, vs = [], []
            for j, (sp, _) in enumerate(splits):
                if sp in summ and key in summ[sp] and not (tag == "reference" and key == "clip_best_of_n"):
                    xs.append(j - 0.4 + bw * (i + 0.5))
                    vs.append(f(summ[sp][key]))
            vals_all += vs
            bars = ax.bar(xs, vs, width=bw - 0.03, color=colors[tag], label=label, zorder=3)
            for b, v in zip(bars, vs):
                ax.text(b.get_x() + b.get_width() / 2, v + 0.4, f"{v:.0f}{unit}" if unit else f"{v:.1f}",
                        ha="center", va="bottom", fontsize=12, color=TEXT)
        ax.set_xticks(range(len(splits)), [s[1] for s in splits])
        lo = 0
        ax.set_ylim(lo, (105 if key == "valid_rate" else max(vals_all) + 3))
        ax.set_title(title, color=TEXT, fontsize=18, pad=14, loc="left")
        ax.grid(axis="y", color=GRID, linewidth=1, zorder=0)
        for sp in ("top", "right", "left"):
            ax.spines[sp].set_visible(False)
        ax.spines["bottom"].set_color(GRID)
        ax.tick_params(axis="both", length=0)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=len(models), frameon=False, fontsize=15, bbox_to_anchor=(0.5, 1.0))
    note = " ".join(sys.argv[2:]) and "best of n: n = 4 for fine-tuned models, 2 for the base model. CLIP: ViT-B/16 prompt-image similarity."
    fig.text(0.01, 0.01, note, color=TEXT2, fontsize=12)
    fig.tight_layout(rect=(0, 0.04, 1, 0.9))
    fig.savefig(out, dpi=100, facecolor=SURFACE)
    print(out)


if __name__ == "__main__":
    main()
