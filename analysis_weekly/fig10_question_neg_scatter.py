#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""图10：各问题类别周度讨论热度 vs 周度负面情绪（散点，按病着色）。"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import opinion_weekly_common as wc

Q_LABELS = [c[0] for c in wc.QUESTION_CATS]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-glob", action="append", default=[])
    ap.add_argument("--start", default="2026-04-01")
    ap.add_argument("--end", default="2026-05-31")
    ap.add_argument("-o", "--output", type=Path, default=Path("analysis_weekly/output/figure10_question_neg_scatter.png"))
    args = ap.parse_args()
    globs = args.data_glob or ["crawl4weibo/data_raw/**/*.jsonl", "MediaCrawler/data/weibo/jsonl/*.jsonl"]
    df = wc.load_posts(globs, args.start, args.end)
    if df.empty:
        raise SystemExit("无数据")

    weeks = wc.week_index_range(df)
    neg_pct = wc.weekly_neg_pct_pivot(df, weeks)

    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    fig, axes = plt.subplots(2, 3, figsize=(12, 7))
    axes = axes.flatten()
    for ki, cat in enumerate(Q_LABELS):
        ax = axes[ki]
        for d in wc.DISEASES:
            xs, ys = [], []
            for w in weeks:
                subw = df[df["week"] == w]
                tot = len(subw)
                heat = 100.0 * len(subw[subw["qcat"] == cat]) / tot if tot else 0.0
                yv = neg_pct.loc[w, d]
                if np.isfinite(yv) and np.isfinite(heat):
                    xs.append(heat)
                    ys.append(float(yv))
            ax.scatter(xs, ys, label=d, color=wc.COLORS[d], s=55, alpha=0.85, edgecolors="white", linewidths=0.5)
        ax.set_xlabel("周度讨论热度（%）")
        ax.set_ylabel("周度负面帖占比（%）")
        ax.set_title(cat, fontsize=9)
        ax.grid(True, alpha=0.25)
        if ki == 0:
            ax.legend(fontsize=7, loc="best")
    fig.suptitle("图10  公众关切问题与周度负面帖占比（按周）", fontsize=11, y=1.01)
    fig.tight_layout()
    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"已保存: {out}")


if __name__ == "__main__":
    main()
