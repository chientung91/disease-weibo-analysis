#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""图3：官方媒体与普通用户发帖量对比（三病三子图，各两个柱）。"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import fig1_three_disease_timeline as f1
import opinion_viz_common as vc


def main() -> None:
    ap = argparse.ArgumentParser(description="图3 官方媒体与普通用户发帖量对比")
    ap.add_argument("--data-glob", action="append", default=[])
    ap.add_argument("--start", default="2026-04-01")
    ap.add_argument("--end", default="2026-05-31")
    ap.add_argument(
        "--official-list",
        type=Path,
        default=Path("analysis_opinion/data/official_media_accounts.txt"),
    )
    ap.add_argument("--official-list-only", action="store_true", help="仅名单判定官方，不用接口/昵称规则")
    ap.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("analysis_opinion/output/figure3_official_vs_user_posts.png"),
    )
    args = ap.parse_args()
    globs = args.data_glob or [
        "crawl4weibo/data_raw/**/*.jsonl",
        "MediaCrawler/data/weibo/jsonl/*.jsonl",
    ]
    start_cn = pd.Timestamp(args.start, tz="Asia/Shanghai").normalize()
    end_day = pd.Timestamp(args.end, tz="Asia/Shanghai").normalize()
    types = frozenset() if args.official_list_only else f1.DEFAULT_OFFICIAL_VERIFIED_TYPES
    df = vc.iter_posts_in_window(
        globs,
        start_cn,
        end_day,
        list_path=args.official_list.resolve(),
        official_verified_types=types,
        use_fig1_rules=not args.official_list_only,
    )
    if df.empty:
        raise SystemExit("无数据")

    fig, axes = plt.subplots(1, 3, figsize=(12, 4), sharey=True)
    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    for ax, d in zip(axes, vc.DISEASES):
        sub = df[df["disease"] == d]
        off_n = int(sub["official"].sum())
        usr_n = int((~sub["official"]).sum())
        x = np.arange(2)
        bars = ax.bar(
            x,
            [off_n, usr_n],
            color=["#34495e", "#95a5a6"],
            width=0.55,
            edgecolor="white",
        )
        ax.set_xticks(x)
        ax.set_xticklabels(["官方媒体\n账号", "普通用户\n账号"])
        ax.set_title(d)
        for b in bars:
            h = b.get_height()
            if h > 0:
                ax.text(b.get_x() + b.get_width() / 2, h, str(int(h)), ha="center", va="bottom", fontsize=9)
    axes[0].set_ylabel("发帖总量（条）")
    fig.suptitle("图3  官方媒体与普通用户发帖量对比", fontsize=12, y=1.02)
    fig.tight_layout()
    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)

    tab = df.groupby(["disease", "official"]).size().unstack(fill_value=0)
    tab.to_csv(out.with_name("figure3_official_user_counts.csv"), encoding="utf-8-sig")
    print(f"已保存: {out}")


if __name__ == "__main__":
    main()
