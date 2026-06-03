#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""图4：官方日均发帖量（柱）+ 首次响应时间（散点，右轴）。首次响应=样本内官方首帖日−样本内任意首帖日。"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import fig1_three_disease_timeline as f1
import opinion_viz_common as vc


def main() -> None:
    ap = argparse.ArgumentParser(description="图4 官方日均发帖与首次响应时间")
    ap.add_argument("--data-glob", action="append", default=[])
    ap.add_argument("--start", default="2026-04-01")
    ap.add_argument("--end", default="2026-05-31")
    ap.add_argument("--official-list", type=Path, default=Path("analysis_opinion/data/official_media_accounts.txt"))
    ap.add_argument("--official-list-only", action="store_true")
    ap.add_argument("-o", "--output", type=Path, default=Path("analysis_opinion/output/figure4_official_daily_response.png"))
    args = ap.parse_args()
    globs = args.data_glob or ["crawl4weibo/data_raw/**/*.jsonl", "MediaCrawler/data/weibo/jsonl/*.jsonl"]
    start_cn = pd.Timestamp(args.start, tz="Asia/Shanghai").normalize()
    end_day = pd.Timestamp(args.end, tz="Asia/Shanghai").normalize()
    n_days = (end_day - start_cn).days + 1
    types = frozenset() if args.official_list_only else f1.DEFAULT_OFFICIAL_VERIFIED_TYPES
    df = vc.iter_posts_in_window(
        globs, start_cn, end_day, list_path=args.official_list.resolve(),
        official_verified_types=types, use_fig1_rules=not args.official_list_only,
    )
    if df.empty:
        raise SystemExit("无数据")

    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    day_idx = vc.build_day_index(start_cn, end_day)
    off = df[df["official"]]
    bars_h = []
    lags = []
    x = np.arange(len(vc.DISEASES))
    for i, d in enumerate(vc.DISEASES):
        cnt = int((df["disease"] == d).sum())
        off_cnt = int(((df["disease"] == d) & df["official"]).sum())
        bars_h.append(off_cnt / max(n_days, 1))
        first_any = df.loc[df["disease"] == d, "day"].min()
        first_off = off.loc[off["disease"] == d, "day"].min() if (off["disease"] == d).any() else pd.NaT
        if pd.isna(first_any) or pd.isna(first_off):
            lags.append(np.nan)
        else:
            lags.append((first_off - first_any).days)

    fig, ax = plt.subplots(figsize=(8, 5))
    w = 0.45
    ax.bar(x - w / 2, bars_h, w, color="#2980b9", label="官方日均发帖量", zorder=2)
    ax.set_xticks(x)
    ax.set_xticklabels(list(vc.DISEASES))
    ax.set_ylabel("官方媒体日均发帖量（条/天）", color="#2980b9")
    ax.tick_params(axis="y", labelcolor="#2980b9")

    ax2 = ax.twinx()
    ax2.scatter(x, lags, s=120, c="#c0392b", zorder=3, label="首次响应间隔（天）", marker="D", edgecolors="white", linewidths=1)
    ax2.set_ylabel("首次响应时间（天，右轴）", color="#c0392b")
    ax2.tick_params(axis="y", labelcolor="#c0392b")
    ax2.axhline(0, color="#bdc3c7", linestyle="--", linewidth=0.8)

    lines, labels = ax.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(lines + lines2, labels + labels2, loc="upper left")
    ax.set_title("图4  官方媒体日均发帖量与首次响应时间")
    ax.grid(True, axis="y", alpha=0.25)
    fig.tight_layout()
    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)

    pd.DataFrame(
        {"disease": vc.DISEASES, "official_daily_avg": bars_h, "first_response_lag_days": lags}
    ).to_csv(out.with_name("figure4_official_daily_response.csv"), index=False, encoding="utf-8-sig")
    print(f"已保存: {out}（研究期 {n_days} 天）")


if __name__ == "__main__":
    main()
