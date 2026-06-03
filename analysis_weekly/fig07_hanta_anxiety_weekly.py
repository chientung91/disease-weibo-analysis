#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""图7：汉坦病毒周度信息缺失焦虑占比折线。"""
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
    ap.add_argument("-o", "--output", type=Path, default=Path("analysis_weekly/output/figure07_hanta_anxiety_weekly.png"))
    args = ap.parse_args()
    globs = args.data_glob or ["crawl4weibo/data_raw/**/*.jsonl", "MediaCrawler/data/weibo/jsonl/*.jsonl"]
    df = wc.load_posts(globs, args.start, args.end)
    df = df[df["disease"] == "汉坦"]
    if df.empty:
        raise SystemExit("无汉坦帖")

    weeks = wc.week_index_range(df)
    y = []
    for w in weeks:
        sw = df[df["week"] == w]
        n = len(sw)
        y.append(100.0 * sw["info_anxiety"].sum() / n if n else np.nan)

    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    fig, ax = plt.subplots(figsize=(8, 4))
    x = np.arange(len(weeks))
    ax.plot(x, y, "o-", color=wc.COLORS["汉坦"], linewidth=2, markersize=8)
    ax.set_xticks(x)
    ax.set_xticklabels([w.strftime("%m-%d") for w in weeks], rotation=15)
    ax.set_ylabel("信息缺失焦虑帖占该周汉坦帖比例（%）")
    ax.set_xlabel("周起始（周一）")
    ax.set_title("图7  汉坦病毒疫情每周信息缺失焦虑演变")
    ax.grid(True, alpha=0.25)
    fig.tight_layout()
    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"已保存: {out}")


if __name__ == "__main__":
    main()
