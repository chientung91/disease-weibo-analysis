#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""图5：官方信息类型百分比堆积（关键词规则四类）。"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import fig1_three_disease_timeline as f1
import opinion_viz_common as vc


def main() -> None:
    ap = argparse.ArgumentParser(description="图5 官方媒体信息类型分布")
    ap.add_argument("--data-glob", action="append", default=[])
    ap.add_argument("--start", default="2026-04-01")
    ap.add_argument("--end", default="2026-05-31")
    ap.add_argument("--official-list", type=Path, default=Path("analysis_opinion/data/official_media_accounts.txt"))
    ap.add_argument("--official-list-only", action="store_true")
    ap.add_argument("-o", "--output", type=Path, default=Path("analysis_opinion/output/figure5_official_info_type_stack.png"))
    args = ap.parse_args()
    globs = args.data_glob or ["crawl4weibo/data_raw/**/*.jsonl", "MediaCrawler/data/weibo/jsonl/*.jsonl"]
    start_cn = pd.Timestamp(args.start, tz="Asia/Shanghai").normalize()
    end_day = pd.Timestamp(args.end, tz="Asia/Shanghai").normalize()
    types = frozenset() if args.official_list_only else f1.DEFAULT_OFFICIAL_VERIFIED_TYPES
    df = vc.iter_posts_in_window(
        globs, start_cn, end_day, list_path=args.official_list.resolve(),
        official_verified_types=types, use_fig1_rules=not args.official_list_only,
    )
    off = df[df["official"]].copy()
    if off.empty:
        raise SystemExit("无官方帖，无法作图5")
    off["info_type"] = off["content"].map(vc.classify_info_type)

    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    mat = []
    for d in vc.DISEASES:
        sub = off[off["disease"] == d]
        if sub.empty:
            mat.append([0, 0, 0, 0])
            continue
        vc_counts = sub["info_type"].value_counts()
        row = [float(vc_counts.get(k, 0)) for k in vc.INFO_ORDER]
        s = sum(row)
        mat.append([x / s * 100.0 for x in row] if s > 0 else [0, 0, 0, 0])
    mat = np.array(mat).T

    colors = ["#1abc9c", "#3498db", "#e74c3c", "#9b59b6"]
    fig, ax = plt.subplots(figsize=(7, 5))
    x = np.arange(len(vc.DISEASES))
    bottom = np.zeros(len(vc.DISEASES))
    for i, (label, color) in enumerate(zip(vc.INFO_ORDER, colors)):
        ax.bar(x, mat[i], bottom=bottom, label=label, color=color, width=0.55, edgecolor="white", linewidth=0.5)
        bottom += mat[i]
    ax.set_xticks(x)
    ax.set_xticklabels(list(vc.DISEASES))
    ax.set_ylabel("占比（%）")
    ax.set_ylim(0, 100)
    ax.set_title("图5  官方媒体信息类型分布（关键词规则，仅官方帖）")
    ax.legend(loc="center left", bbox_to_anchor=(1.02, 0.5), fontsize=8)
    fig.tight_layout()
    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)

    pd.DataFrame(mat.T, columns=vc.INFO_ORDER, index=list(vc.DISEASES)).to_csv(
        out.with_name("figure5_official_info_type_pct.csv"), encoding="utf-8-sig"
    )
    print(f"已保存: {out}")


if __name__ == "__main__":
    main()
