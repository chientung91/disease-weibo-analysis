#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""图2：上-三地分组柱发帖量；下-三地分组柱平均周度负面情绪指数。"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import opinion_weekly_common as wc


def mean_weekly_neg_pct(df: pd.DataFrame, region: str, disease: str) -> float:
    """研究期内该地区该病「各周负面帖占比」的算术平均（%）。"""
    sub = df[(df["region"] == region) & (df["disease"] == disease)]
    if sub.empty:
        return float("nan")
    weeks = wc.ordered_weeks(sub)
    vals = []
    for w in weeks:
        sw = sub[sub["week"] == w]
        n = len(sw)
        if n == 0:
            continue
        vals.append(100.0 * sw["is_neg"].sum() / n)
    return float(np.mean(vals)) if vals else float("nan")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-glob", action="append", default=[])
    ap.add_argument("--start", default="2026-04-01")
    ap.add_argument("--end", default="2026-05-31")
    ap.add_argument("-o", "--output", type=Path, default=Path("analysis_weekly/output/figure02_region_posts_neg.png"))
    args = ap.parse_args()
    globs = args.data_glob or ["crawl4weibo/data_raw/**/*.jsonl", "MediaCrawler/data/weibo/jsonl/*.jsonl"]
    df = wc.load_posts(globs, args.start, args.end)
    df = df[df["region"].notna()]
    if df.empty:
        raise SystemExit("无三地数据")

    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9, 7), sharex=False)
    x = np.arange(len(wc.REGIONS))
    w = 0.24
    for i, d in enumerate(wc.DISEASES):
        tops = [int(((df["region"] == r) & (df["disease"] == d)).sum()) for r in wc.REGIONS]
        ax1.bar(x + (i - 1) * w, tops, w, label=d, color=wc.COLORS[d], edgecolor="white")
    ax1.set_xticks(x)
    ax1.set_xticklabels(list(wc.REGIONS))
    ax1.set_ylabel("累积发帖量（条）")
    ax1.set_title("上：三地舆情热度")
    ax1.legend(title="疾病")
    ax1.grid(True, axis="y", alpha=0.25)

    for i, d in enumerate(wc.DISEASES):
        means = [mean_weekly_neg_pct(df, r, d) for r in wc.REGIONS]
        means = [0 if not np.isfinite(m) else m for m in means]
        ax2.bar(x + (i - 1) * w, means, w, label=d, color=wc.COLORS[d], edgecolor="white")
    ax2.set_xticks(x)
    ax2.set_xticklabels(list(wc.REGIONS))
    ax2.set_ylabel("平均周度负面帖占比（%）")
    ax2.set_title("下：各地区各病各周负面帖占比的算术平均")
    ax2.legend(title="疾病")
    ax2.grid(True, axis="y", alpha=0.25)
    fig.suptitle("图2  三地舆情热度与负面情绪对比", fontsize=12, y=0.995)
    fig.tight_layout()
    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"已保存: {out}")


if __name__ == "__main__":
    main()
