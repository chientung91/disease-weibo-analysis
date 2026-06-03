#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""图12：周度负面情绪三线 + 关键事件垂直虚线（见 data/key_events.txt）。"""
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
    ap.add_argument("--events", type=Path, default=Path("analysis_weekly/data/key_events.txt"))
    ap.add_argument("-o", "--output", type=Path, default=Path("analysis_weekly/output/figure12_key_events.png"))
    args = ap.parse_args()
    globs = args.data_glob or ["crawl4weibo/data_raw/**/*.jsonl", "MediaCrawler/data/weibo/jsonl/*.jsonl"]
    df = wc.load_posts(globs, args.start, args.end)
    if df.empty:
        raise SystemExit("无数据")

    weeks = wc.week_index_range(df)
    w_to_x = {w: i for i, w in enumerate(weeks)}
    neg_pct = wc.weekly_neg_pct_pivot(df, weeks)

    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    x = np.arange(len(weeks))
    fig, ax = plt.subplots(figsize=(10, 4.5))
    for d in wc.DISEASES:
        ax.plot(x, neg_pct[d].values, "o-", color=wc.COLORS[d], linewidth=2, label=d)
    for ev_ts, lab in wc.load_key_events(args.events.resolve()):
        ws = wc.week_start_monday(ev_ts)
        if ws in w_to_x:
            xi = w_to_x[ws]
            ax.axvline(xi, color="#7f8c8d", linestyle="--", linewidth=1.2, alpha=0.9)
            ax.text(
                xi,
                ax.get_ylim()[1] * 0.92,
                lab[:20] + ("…" if len(lab) > 20 else ""),
                rotation=90,
                va="top",
                ha="center",
                fontsize=7,
            )
    ax.set_xticks(x)
    ax.set_xticklabels([w.strftime("%m-%d") for w in weeks], rotation=15)
    ax.set_ylabel("每周负面帖占比（%）")
    ax.set_xlabel("周起始（周一）")
    ax.set_ylim(-5, 110)
    ax.set_title("图12  关键事件标注 + 负面情绪周度走势")
    ax.legend(loc="best")
    ax.grid(True, alpha=0.25)
    fig.tight_layout()
    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"已保存: {out}")


if __name__ == "__main__":
    main()
