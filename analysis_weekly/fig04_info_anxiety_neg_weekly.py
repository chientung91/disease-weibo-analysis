#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""图4：三病分面，周度信息缺失焦虑占比 vs 周度负面情绪指数。"""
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
    ap.add_argument("-o", "--output", type=Path, default=Path("analysis_weekly/output/figure04_anxiety_neg_weekly.png"))
    args = ap.parse_args()
    globs = args.data_glob or ["crawl4weibo/data_raw/**/*.jsonl", "MediaCrawler/data/weibo/jsonl/*.jsonl"]
    df = wc.load_posts(globs, args.start, args.end)
    if df.empty:
        raise SystemExit("无数据")

    weeks = wc.week_index_range(df)
    anx = pd.DataFrame(index=weeks, columns=list(wc.DISEASES), dtype=float)
    neg_pct = wc.weekly_neg_pct_pivot(df, weeks)
    for w in weeks:
        sub = df[df["week"] == w]
        for d in wc.DISEASES:
            sd = sub[sub["disease"] == d]
            n = len(sd)
            if n == 0:
                anx.loc[w, d] = np.nan
            else:
                anx.loc[w, d] = 100.0 * sd["info_anxiety"].sum() / n

    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    x = np.arange(len(weeks))
    labels = [w.strftime("%m-%d") for w in weeks]

    fig, axes = plt.subplots(3, 1, figsize=(9, 8), sharex=True)
    for ax, d in zip(axes, wc.DISEASES):
        ax.plot(x, anx[d].values, "s--", color="#8e44ad", linewidth=1.8, markersize=6, label="信息缺失焦虑占比")
        ax.plot(x, neg_pct[d].values, "o-", color=wc.COLORS[d], linewidth=1.8, markersize=6, label="负面帖占比")
        ax.set_ylabel(f"{d}\n（%）")
        ax.set_ylim(-5, 105)
        ax.legend(loc="upper right", fontsize=8)
        ax.grid(True, alpha=0.25)
    axes[-1].set_xticks(x)
    axes[-1].set_xticklabels(labels, rotation=15)
    axes[-1].set_xlabel("周起始（周一）")
    fig.suptitle("图4  信息缺失焦虑与负面情绪（周度）", fontsize=11, y=0.995)
    fig.tight_layout()
    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"已保存: {out}")


if __name__ == "__main__":
    main()
