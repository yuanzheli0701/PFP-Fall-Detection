#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Quality summary figure for the imported TimeGAN generation output.

Reads results/timegan_validation.json (produced by validate_timegan_output.py) and
writes figures/timegan_quality_summary.png plus a light-theme variant.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"

LIGHT = {
    "bg": "#F7FBFF",
    "panel": "#FFFFFF",
    "text": "#0B1F33",
    "muted": "#60758A",
    "grid": "#D9E7F3",
    "fall": "#E11D48",
    "non_fall": "#2563EB",
    "accent": "#0891B2",
}


def style(ax, cfg):
    ax.set_facecolor(cfg["panel"])
    for spine in ax.spines.values():
        spine.set_color(cfg["grid"])
    ax.tick_params(colors=cfg["muted"], labelsize=8)
    ax.grid(color=cfg["grid"], linewidth=0.6, alpha=0.9)
    ax.set_axisbelow(True)
    ax.title.set_color(cfg["text"])


def main() -> None:
    payload = json.loads((RESULTS / "timegan_validation.json").read_text(encoding="utf-8"))
    generators = payload["generators"]
    proxy = payload["separability_proxy"]
    cfg = LIGHT
    FIGURES.mkdir(exist_ok=True)

    fig, axes = plt.subplots(2, 2, figsize=(11.5, 7.4), facecolor=cfg["bg"])
    fig.suptitle(
        "TimeGAN synthetic data - independent QA",
        color=cfg["text"],
        fontsize=13,
        fontweight="bold",
    )

    # 1. Cross-fold separability proxy
    ax = axes[0, 0]
    folds = [row["held_out_fold"].replace("Fold_", "") for row in proxy["folds"]]
    values = [row["balanced_accuracy"] for row in proxy["folds"]]
    ax.bar(folds, values, color=cfg["accent"], width=0.65)
    ax.axhline(0.5, color=cfg["muted"], linestyle="--", linewidth=1)
    ax.text(-0.45, 0.515, "chance", color=cfg["muted"], fontsize=7, ha="left")
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("balanced accuracy", color=cfg["muted"], fontsize=8)
    ax.set_title("Synthetic-only LOSO proxy (mean %.3f)" % proxy["mean"]["balanced_accuracy"], fontsize=9, loc="left")
    style(ax, cfg)

    # 2. Diversity: nearest-neighbour distance over feature scale
    ax = axes[0, 1]
    folds_order = [f"Fold_{index:02d}" for index in range(1, 11)]
    positions = np.arange(len(folds_order))
    for label, key, color, offset in (
        ("FALL", "FALL", cfg["fall"], -0.19),
        ("NON_FALL", "NON_FALL", cfg["non_fall"], 0.19),
    ):
        ys = [
            next(g["nn_distance_ratio"] for g in generators if g["fold_id"] == fold and g["class_label"] == key)
            for fold in folds_order
        ]
        ax.bar(positions + offset, ys, width=0.36, color=color, label=label)
    ax.set_xticks(positions)
    ax.set_xticklabels([f.replace("Fold_", "") for f in folds_order], fontsize=7)
    ax.set_xlabel("fold", color=cfg["muted"], fontsize=8)
    ax.set_ylabel("nn distance / feature scale", color=cfg["muted"], fontsize=8)
    ax.set_title("Sample diversity per generator", fontsize=9, loc="left")
    ax.legend(frameon=False, fontsize=7, labelcolor=cfg["text"])
    style(ax, cfg)

    # 3. Distribution alignment: per-feature mean gap in standard deviations
    ax = axes[1, 0]
    for key, color, offset in (("FALL", cfg["fall"], -0.19), ("NON_FALL", cfg["non_fall"], 0.19)):
        ys = [
            next(g["mean_gap_std"] for g in generators if g["fold_id"] == fold and g["class_label"] == key)
            for fold in folds_order
        ]
        ax.bar(positions + offset, ys, width=0.36, color=color)
    ax.axhline(0.5, color=cfg["muted"], linestyle="--", linewidth=1)
    ax.set_xticks(positions)
    ax.set_xticklabels([f.replace("Fold_", "") for f in folds_order], fontsize=7)
    ax.set_xlabel("fold", color=cfg["muted"], fontsize=8)
    ax.set_ylabel("median |mean gap| (std)", color=cfg["muted"], fontsize=8)
    ax.set_title("Synthetic vs real training mean (FALL red / NON_FALL blue)", fontsize=9, loc="left")
    style(ax, cfg)

    # 4. Volume: real training samples vs synthetic samples
    ax = axes[1, 1]
    for gen in generators:
        color = cfg["fall"] if gen["class_label"] == "FALL" else cfg["non_fall"]
        ax.scatter(gen["n_real"], gen["n_synthetic"], s=34, color=color, alpha=0.85, edgecolor="white", linewidth=0.5)
    limits = np.array([50, 1200])
    ax.plot(limits, 5 * limits, color=cfg["muted"], linestyle=":", linewidth=1)
    ax.text(60, 420, "x5 multiplier", color=cfg["muted"], fontsize=7, rotation=22)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("real training samples", color=cfg["muted"], fontsize=8)
    ax.set_ylabel("synthetic samples", color=cfg["muted"], fontsize=8)
    ax.set_title("Augmentation volume per generator", fontsize=9, loc="left")
    style(ax, cfg)

    fig.tight_layout(rect=(0, 0, 1, 0.95))
    out = FIGURES / "timegan_quality_summary.png"
    fig.savefig(out, dpi=190, facecolor=cfg["bg"])
    plt.close(fig)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
