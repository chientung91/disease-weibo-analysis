#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""图9：三病分面，官方四类信息日占比堆叠 + 个人负面情绪折线（右轴）。"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import fig1_three_disease_timeline as f1
import opinion_viz_common as vc


def main() -> None:
    ap = argparse.ArgumentParser(description="图9 疫情阶段官方策略与情绪")
    ap.add_argument("--data-glob", action="append", default=[])
    ap.add_argument("--start", default="2025-11-01")
    ap.add_argument("--end", default="2026-05-01")
    ap.add_argument("--official-list", type=Path, default=Path("analysis_opinion/data/official_media_accounts.txt"))
    ap.add_argument("--official-list-only", action="store_true")
    ap.add_argument("-o", "--output", type=Path, default=Path("analysis_opinion/output/figure9_official_phase_strategy.png"))
    args = ap.parse_args()
    globs = args.data_glob or ["crawl4weibo/data_raw/**/*.jsonl", "MediaCrawler/data/weibo/jsonl/*.jsonl"]
    start_cn = pd.Timestamp(args.start, tz="Asia/Shanghai").normalize()
    end_day = pd.Timestamp(args.end, tz="Asia/Shanghai").normalize()
    day_index = vc.build_day_index(start_cn, end_day)
    types = frozenset() if args.official_list_only else f1.DEFAULT_OFFICIAL_VERIFIED_TYPES
    df = vc.iter_posts_in_window(
        globs, start_cn, end_day, list_path=args.official_list.resolve(),
        official_verified_types=types, use_fig1_rules=not args.official_list_only,
    )
    if df.empty:
        raise SystemExit("无数据")

    _, neg_norm = vc.daily_personal_neg_pivot(df, day_index, neg_smooth_window=7)
    off = df[df["official"]].copy()
    off["info_type"] = off["content"].map(vc.classify_info_type)

    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    colors = ["#1abc9c", "#3498db", "#e74c3c", "#9b59b6"]
    x = day_index.to_pydatetime()

    fig, axes = plt.subplots(3, 1, figsize=(12, 10), sharex=True)
    for ax, d in zip(axes, vc.DISEASES):
        sub = off[off["disease"] == d]
        if sub.empty:
            stacks = [np.zeros(len(day_index)) for _ in vc.INFO_ORDER]
        else:
            g = sub.groupby(["day", "info_type"]).size().unstack(fill_value=0).reindex(day_index).fillna(0)
            for k in vc.INFO_ORDER:
                if k not in g.columns:
                    g[k] = 0.0
            g = g[list(vc.INFO_ORDER)]
            tot = g.sum(axis=1).replace(0, np.nan)
            pct = g.div(tot, axis=0).fillna(0) * 100.0
            stacks = [pct[k].to_numpy() for k in vc.INFO_ORDER]
        ax.stackplot(x, *stacks, labels=list(vc.INFO_ORDER), colors=colors, alpha=0.55)
        ax.set_ylabel(f"{d}\n官方信息%", fontsize=9)
        ax.set_ylim(0, 100)
        ax2 = ax.twinx()
        ax2.plot(x, neg_norm[d].values, color="#2c3e50", linewidth=1.8, label="个人负面情绪指数")
        ax2.set_ylabel("负面情绪(0–100)", color="#2c3e50", fontsize=8)
        ax2.tick_params(axis="y", labelcolor="#2c3e50")
        ax2.set_ylim(-5, 105)
        if d == vc.DISEASES[0]:
            ax.legend(loc="upper left", fontsize=7, ncol=2)
            ax2.legend(loc="upper right", fontsize=7)
    axes[-1].set_xlabel("日期")
    axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    axes[-1].xaxis.set_major_locator(mdates.MonthLocator())
    fig.autofmt_xdate()
    fig.suptitle("图9  疫情不同阶段官方媒体策略与情绪（官方四类占比+个人情绪）", fontsize=11, y=0.995)
    fig.tight_layout()
    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"已保存: {out}")


if __name__ == "__main__":
    main()
