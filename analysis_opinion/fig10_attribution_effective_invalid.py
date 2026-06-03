#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""图10：有效/无效官方时段下负面帖归因（关键词规则；非 LLM）。"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import fig1_three_disease_timeline as f1
import opinion_viz_common as vc


def mark_effective_days(neg: pd.Series) -> set[pd.Timestamp]:
    """连续三日下降且 (neg[t-2]-neg[t])>10 的最后一日 t 计入有效集合（按病）。"""
    s = neg.dropna()
    good: set[pd.Timestamp] = set()
    idx = s.index
    v = s.to_numpy(dtype=float)
    for i in range(2, len(v)):
        if v[i] < v[i - 1] < v[i - 2] and (v[i - 2] - v[i]) > 10:
            good.add(idx[i])
    return good


def mark_invalid_days(off_days: np.ndarray, neg: pd.Series) -> set[pd.Timestamp]:
    """官方发帖日 t：若 neg[t+3] 存在且 > neg[t] 则 t 为无效触发日。"""
    bad: set[pd.Timestamp] = set()
    s = neg.dropna()
    idx_list = list(s.index)
    pos = {d: i for i, d in enumerate(idx_list)}
    v = s.to_numpy(dtype=float)
    for t in off_days:
        if t not in pos:
            continue
        i = pos[t]
        if i + 3 < len(v) and v[i + 3] > v[i]:
            bad.add(t)
    return bad


def main() -> None:
    ap = argparse.ArgumentParser(description="图10 归因分布（有效/无效时段）")
    ap.add_argument("--data-glob", action="append", default=[])
    ap.add_argument("--start", default="2026-04-01")
    ap.add_argument("--end", default="2026-05-31")
    ap.add_argument("--official-list", type=Path, default=Path("analysis_opinion/data/official_media_accounts.txt"))
    ap.add_argument("--official-list-only", action="store_true")
    ap.add_argument("-o", "--output", type=Path, default=Path("analysis_opinion/output/figure10_attribution_effective_invalid.png"))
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
    off = df[df["official"]]
    df_p = df[~df["official"]].copy()
    df_p["pos"] = df_p["content"].map(lambda c: f1.sentiment_positive_score(c))
    df_neg = df_p[df_p["pos"] <= f1.NEGATIVE_THRESHOLD].copy()

    eff_days: set[pd.Timestamp] = set()
    inv_days: set[pd.Timestamp] = set()
    for d in vc.DISEASES:
        eff_days |= mark_effective_days(neg_norm[d])
        od = off[off["disease"] == d]["day"].unique()
        inv_days |= mark_invalid_days(od, neg_norm[d])

    def bucket(day: pd.Timestamp) -> Optional[str]:
        if day in eff_days:
            return "effective"
        if day in inv_days:
            return "invalid"
        return None

    df_neg["bucket"] = df_neg["day"].map(bucket)
    df_use = df_neg[df_neg["bucket"].notna()].copy()
    if df_use.empty:
        raise SystemExit("未检测到有效/无效时段（样本或规则过严），可放宽时间窗或检查数据")

    df_use["attr"] = df_use["content"].map(vc.classify_attribution)

    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    fig, ax = plt.subplots(figsize=(6, 5))
    x = np.arange(2)
    w = 0.55
    bottoms = np.zeros(2)
    colors = ["#c0392b", "#e67e22", "#f1c40f", "#8e44ad", "#34495e"]
    for i, cat in enumerate(vc.ATTR_ORDER):
        counts = []
        for b in ("effective", "invalid"):
            sub = df_use[df_use["bucket"] == b]
            c = int((sub["attr"] == cat).sum())
            counts.append(c)
        arr = np.array(counts, dtype=float)
        pct = arr / arr.sum() * 100.0 if arr.sum() > 0 else arr
        ax.bar(x, pct, w, bottom=bottoms, label=cat, color=colors[i], edgecolor="white", linewidth=0.4)
        bottoms += pct
    ax.set_xticks(x)
    ax.set_xticklabels(["官方发布\n有效时段", "官方发布\n无效时段"])
    ax.set_ylabel("占比（%）")
    ax.set_ylim(0, 100)
    ax.set_title("图10  负面帖归因（关键词规则；非大模型）")
    ax.legend(loc="center left", bbox_to_anchor=(1.02, 0.5), fontsize=8)
    fig.tight_layout()
    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    df_use.to_csv(out.with_name("figure10_attributed_posts.csv"), index=False, encoding="utf-8-sig")
    print(f"已保存: {out}（负面帖在有效/无效日 {len(df_use)} 条）")


if __name__ == "__main__":
    main()
