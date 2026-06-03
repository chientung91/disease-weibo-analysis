#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""图11：负面个人帖四类情绪占比（关键词规则）。"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import fig1_three_disease_timeline as f1
import opinion_viz_common as vc


def main() -> None:
    ap = argparse.ArgumentParser(description="图11 负面情绪类型分布")
    ap.add_argument("--data-glob", action="append", default=[])
    ap.add_argument("--start", default="2026-04-01")
    ap.add_argument("--end", default="2026-05-31")
    ap.add_argument("--official-list", type=Path, default=Path("analysis_opinion/data/official_media_accounts.txt"))
    ap.add_argument("--official-list-only", action="store_true")
    ap.add_argument("-o", "--output", type=Path, default=Path("analysis_opinion/output/figure11_negative_emotion_stack.png"))
    args = ap.parse_args()
    globs = args.data_glob or ["crawl4weibo/data_raw/**/*.jsonl", "MediaCrawler/data/weibo/jsonl/*.jsonl"]
    start_cn = pd.Timestamp(args.start, tz="Asia/Shanghai").normalize()
    end_day = pd.Timestamp(args.end, tz="Asia/Shanghai").normalize()
    types = frozenset() if args.official_list_only else f1.DEFAULT_OFFICIAL_VERIFIED_TYPES
    df = vc.iter_posts_in_window(
        globs, start_cn, end_day, list_path=args.official_list.resolve(),
        official_verified_types=types, use_fig1_rules=not args.official_list_only,
    )
    df_p = df[~df["official"]].copy()
    df_p["pos"] = df_p["content"].map(lambda c: f1.sentiment_positive_score(c))
    df_neg = df_p[df_p["pos"] <= f1.NEGATIVE_THRESHOLD].copy()
    if df_neg.empty:
        raise SystemExit("无负面个人帖")
    df_neg["emo"] = df_neg["content"].map(vc.classify_emotion_type)

    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    mat = []
    for d in vc.DISEASES:
        sub = df_neg[df_neg["disease"] == d]
        if sub.empty:
            mat.append([0, 0, 0, 0])
            continue
        c = sub["emo"].value_counts()
        row = [float(c.get(k, 0)) for k in vc.EMO_ORDER]
        s = sum(row)
        mat.append([x / s * 100 for x in row] if s else [0, 0, 0, 0])
    mat = np.array(mat).T
    colors = ["#8e44ad", "#c0392b", "#f39c12", "#2980b9"]
    fig, ax = plt.subplots(figsize=(7, 5))
    x = np.arange(len(vc.DISEASES))
    bottom = np.zeros(len(vc.DISEASES))
    for i, (lab, c) in enumerate(zip(vc.EMO_ORDER, colors)):
        ax.bar(x, mat[i], bottom=bottom, label=lab, color=c, width=0.55, edgecolor="white", linewidth=0.5)
        bottom += mat[i]
    ax.set_xticks(x)
    ax.set_xticklabels(list(vc.DISEASES))
    ax.set_ylabel("占比（%）")
    ax.set_ylim(0, 100)
    ax.set_title("图11  三种疾病负面情绪类型分布（个人负面帖，关键词规则）")
    ax.legend(loc="center left", bbox_to_anchor=(1.02, 0.5), fontsize=9)
    fig.tight_layout()
    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    pd.DataFrame(mat.T, columns=list(vc.EMO_ORDER), index=list(vc.DISEASES)).to_csv(
        out.with_name("figure11_emotion_pct.csv"), encoding="utf-8-sig"
    )
    print(f"已保存: {out}")


if __name__ == "__main__":
    main()
