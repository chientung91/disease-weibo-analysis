#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""图9：三地 × 三病 信息缺失焦虑占比分组柱。"""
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
    ap.add_argument("-o", "--output", type=Path, default=Path("analysis_weekly/output/figure09_region_anxiety_bars.png"))
    args = ap.parse_args()
    globs = args.data_glob or ["crawl4weibo/data_raw/**/*.jsonl", "MediaCrawler/data/weibo/jsonl/*.jsonl"]
    df = wc.load_posts(globs, args.start, args.end)
    df = df[df["region"].notna()]
    if df.empty:
        raise SystemExit("无三地数据")

    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    x = np.arange(len(wc.REGIONS))
    w = 0.24
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for i, d in enumerate(wc.DISEASES):
        pcts = []
        for r in wc.REGIONS:
            sub = df[(df["region"] == r) & (df["disease"] == d)]
            n = len(sub)
            pcts.append(100.0 * sub["info_anxiety"].sum() / n if n else 0.0)
        ax.bar(x + (i - 1) * w, pcts, w, label=d, color=wc.COLORS[d], edgecolor="white")
    ax.set_xticks(x)
    ax.set_xticklabels(list(wc.REGIONS))
    ax.set_ylabel("信息缺失焦虑占比（%）")
    ax.set_title("图9  不同地区的信息缺失焦虑对比")
    ax.legend(title="疾病")
    ax.grid(True, axis="y", alpha=0.25)
    fig.tight_layout()
    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"已保存: {out}")


if __name__ == "__main__":
    main()
