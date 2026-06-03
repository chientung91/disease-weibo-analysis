#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""图3：信息缺失焦虑占该病总帖比例（关键词；大模型复核需外接）。"""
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
    ap.add_argument("-o", "--output", type=Path, default=Path("analysis_weekly/output/figure03_info_anxiety_pct.png"))
    args = ap.parse_args()
    globs = args.data_glob or ["crawl4weibo/data_raw/**/*.jsonl", "MediaCrawler/data/weibo/jsonl/*.jsonl"]
    df = wc.load_posts(globs, args.start, args.end)
    if df.empty:
        raise SystemExit("无数据")

    pcts = []
    for d in wc.DISEASES:
        sub = df[df["disease"] == d]
        n = len(sub)
        pcts.append(100.0 * sub["info_anxiety"].sum() / n if n else 0.0)

    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    fig, ax = plt.subplots(figsize=(6, 4.5))
    x = np.arange(len(wc.DISEASES))
    ax.bar(x, pcts, color=[wc.COLORS[d] for d in wc.DISEASES], edgecolor="white", width=0.5)
    ax.set_xticks(x)
    ax.set_xticklabels(list(wc.DISEASES))
    ax.set_ylabel("占比（%）")
    ax.set_ylim(0, max(pcts) * 1.25 if max(pcts) > 0 else 1)
    ax.set_title("图3  信息缺失焦虑占比（关键词规则，可叠加 LLM 复核）")
    for i, v in enumerate(pcts):
        ax.text(i, v, f"{v:.1f}%", ha="center", va="bottom", fontsize=9)
    fig.tight_layout()
    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    pd.Series(pcts, index=list(wc.DISEASES)).to_csv(
        out.with_name("figure03_info_anxiety_pct.csv"), encoding="utf-8-sig"
    )
    print(f"已保存: {out}")


if __name__ == "__main__":
    main()
