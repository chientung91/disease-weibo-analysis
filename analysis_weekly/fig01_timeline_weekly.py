#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""图1：按周堆叠发帖量 + 按周负面情绪折线（各病 min-max 0-100）。"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import opinion_weekly_common as wc


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-glob", action="append", default=[])
    ap.add_argument("--start", default="2026-04-01")
    ap.add_argument("--end", default="2026-05-31")
    ap.add_argument("-o", "--output", type=Path, default=Path("analysis_weekly/output/figure01_timeline_weekly.png"))
    args = ap.parse_args()
    globs = args.data_glob or ["crawl4weibo/data_raw/**/*.jsonl", "MediaCrawler/data/weibo/jsonl/*.jsonl"]
    df = wc.load_posts(globs, args.start, args.end)
    if df.empty:
        raise SystemExit("无数据")

    weeks = wc.week_index_range(df)
    counts = (
        df.groupby(["week", "disease"])
        .size()
        .unstack(fill_value=0)
        .reindex(weeks)
        .fillna(0)
        .reindex(columns=list(wc.DISEASES))
        .fillna(0)
    )

    raw = wc.weekly_neg_pct_pivot(df, weeks)
    neg_pct = raw

    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    x = np.arange(len(weeks))
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.stackplot(
        x,
        *[counts[d].values for d in wc.DISEASES],
        labels=[f"{d} 发帖" for d in wc.DISEASES],
        colors=[wc.COLORS[d] for d in wc.DISEASES],
        alpha=0.55,
    )
    ax.set_ylabel("每周发帖总量（条）")
    ax.set_xticks(x)
    ax.set_xticklabels([w.strftime("%m-%d") for w in weeks], rotation=15)
    ax2 = ax.twinx()
    for d in wc.DISEASES:
        ax2.plot(x, neg_pct[d].values, "o-", color=wc.COLORS[d], linewidth=2, label=f"{d} 负面帖占比")
    ax2.set_ylabel("每周负面帖占比（%，SnowNLP≤0.4）")
    ax2.set_ylim(-5, 105)
    ax.set_title("图1  三种疾病舆情时间线总览（2026年4–5月·按周）")
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper left", fontsize=8, ncol=2)
    ax.grid(True, axis="y", alpha=0.25)
    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    counts.to_csv(out.with_name("figure01_weekly_counts.csv"), encoding="utf-8-sig")
    neg_pct.to_csv(out.with_name("figure01_weekly_neg_pct.csv"), encoding="utf-8-sig")
    print(f"已保存: {out}（周数={len(weeks)}）")


if __name__ == "__main__":
    main()
