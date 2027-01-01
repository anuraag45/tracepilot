"""Draw only measured results and export the same figures as PNG and SVG."""

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

OUTPUT = Path("dist/figures")


def write(fig, stem):
    for suffix in ("png", "svg"):
        fig.savefig(OUTPUT / f"{stem}.{suffix}", dpi=165, bbox_inches="tight")
    plt.close(fig)


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    dev = json.loads(Path("results/dev_deterministic.json").read_text(encoding="utf-8"))
    methods = dev["methods"]
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.9))
    for index, name in enumerate(("top1", "top3")):
        axis = axes[index]
        bars = axis.bar(["BARO", "Rule-based"], [methods[key][name] for key in ("B0", "B1")],
                        color=["#2c5778", "#287e9a"])
        axis.bar_label(bars, labels=[f"{bar.get_height():.1%}\n(n={dev['count']})" for bar in bars], padding=3)
        axis.set_ylim(0, 1.15)
        axis.yaxis.set_major_formatter(PercentFormatter(1))
        delta = methods["B1"]["paired_vs_b0"][name + "_delta"]
        low, high = (100 * value for value in delta["ci95"])
        axis.set_title(f"Top-{1 if index == 0 else 3}")
        axis.set_xlabel(f"Paired delta 95% CI [{low:+.1f}, {high:+.1f}] pp")
        axis.spines[["right", "top"]].set_visible(False)
    fig.suptitle(f"Deterministic development results (n={dev['count']})", fontweight="bold")
    fig.tight_layout()
    write(fig, "development_comparison")

    faults = sorted(methods["B0"]["breakdown"]["fault"])
    matrix = [[methods[key]["breakdown"]["fault"][fault]["top1"] for key in ("B0", "B1")]
              for fault in faults]
    fig, axis = plt.subplots(figsize=(5.8, 4.1))
    scale = axis.imshow(matrix, cmap="Blues", vmin=0, vmax=1, aspect="auto")
    labels = [f"{fault} (n={methods['B0']['breakdown']['fault'][fault]['n']})" for fault in faults]
    axis.set(xticks=[0, 1], xticklabels=["BARO", "Rule-based"], yticks=range(len(faults)), yticklabels=labels,
             title="Development Top-1 by fault")
    for y, row in enumerate(matrix):
        for x, score in enumerate(row):
            axis.text(x, y, f"{score:.1%}", ha="center", va="center", color="white" if score > .65 else "#12293d")
    fig.colorbar(scale, ax=axis, format=PercentFormatter(1))
    write(fig, "development_fault_heatmap")

    final = Path("results/test_ablations.json")
    if not final.is_file():
        return
    value = json.loads(final.read_text(encoding="utf-8"))
    if not value.get("complete"):
        return
    name = value["selected"]
    methods = value["methods"]
    live = methods[name]
    fig, (left, right) = plt.subplots(1, 2, figsize=(10.2, 4.4), layout="constrained")
    metrics = ("top1", "top3", "avg5")
    labels = ("Top-1", "Top-3", "Avg@5")
    for offset, key, label, color in ((-.24, "B0", "BARO", "#334a64"), (0, "B1", "Rule-based", "#869eb5"),
                                     (.24, name, name, "#087f78")):
        vals = [live["aggregate"][m]["mean"] if key == name else methods[key][m] for m in metrics]
        bars = left.barh([2 - i - offset for i in range(3)], vals, height=.21, color=color, label=label)
        left.bar_label(bars, labels=[f"{v:.1%}" for v in vals], padding=3, fontsize=8)
    left.set(xlim=(0, 1.14), title="Service ranking accuracy", yticks=[2, 1, 0], yticklabels=labels)
    left.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    left.legend(loc="upper center", bbox_to_anchor=(.5, -.09), ncol=3, frameon=False, fontsize=9)
    right.axvline(0, color="#869eb5", ls="--", lw=1)
    for i, m in enumerate(metrics):
        delta = live["paired_vs_b0"][m + "_delta"]
        lo, hi = [v * 100 for v in delta["ci95"]]
        mid = delta["estimate"] * 100
        right.plot([lo, hi], [2-i, 2-i], color="#087f78", lw=3)
        right.scatter(mid, 2-i, color="#173756", s=48, zorder=3)
        right.text(mid, 2.16-i, f"{mid:+.2f} pp", ha="center", fontsize=9)
    right.set(yticks=[2, 1, 0], yticklabels=labels, ylim=left.get_ylim(), title=f"{name} minus BARO",
              xlabel="Percentage points with paired 95% bootstrap intervals")
    for ax in (left, right):
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.tick_params(axis="y", length=0)
        ax.grid(axis="x", alpha=.16)
        ax.set_axisbelow(True)
    fig.suptitle(f"Held-out comparison across {value['count']} incidents", fontweight="bold", fontsize=15)
    write(fig, "held_out_comparison")

    runs = [(key, entry) for key, entry in value["methods"].items() if key.startswith("M")]
    fig, axis = plt.subplots(figsize=(6.5, 4.1))
    centers = [entry["case_bootstrap"]["top1"]["estimate"] for _, entry in runs]
    intervals = [entry["case_bootstrap"]["top1"]["ci95"] for _, entry in runs]
    axis.bar([key for key, _ in runs], centers, yerr=[
        [max(0, middle - bounds[0]) for middle, bounds in zip(centers, intervals)],
        [max(0, bounds[1] - middle) for middle, bounds in zip(centers, intervals)],
    ], color="#287e9a", capsize=5)
    axis.set(ylabel="Mean Top-1", title="Frozen Top-1 with case-bootstrap interval")
    axis.yaxis.set_major_formatter(PercentFormatter(1))
    write(fig, "held_out_ablation")

    fig, axis = plt.subplots(figsize=(6.5, 4.1))
    for index, (key, entry) in enumerate(runs):
        cost, accuracy = entry["cost_per_case_usd"], entry["aggregate"]["top1"]["mean"]
        axis.scatter(cost, accuracy, label=key, marker=("o", "s", "^")[index % 3], s=65)
    axis.set(xlabel="Measured USD per case", ylabel="Mean Top-1", title="Held-out accuracy vs. cost")
    axis.yaxis.set_major_formatter(PercentFormatter(1))
    axis.legend()
    write(fig, "held_out_cost_vs_accuracy")


if __name__ == "__main__":
    main()
