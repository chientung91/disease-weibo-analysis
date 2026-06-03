#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""图8：三地官方策略雷达（代理指标，无评论数据时部分维度为启发式）。"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import fig1_three_disease_timeline as f1
import opinion_viz_common as vc

REGIONS = ("北京", "上海", "广东")
DIM_LABELS = ("官方发帖量\n相对值", "信息回应性\n(首应快)", "情感错位风险\n(低情感类优)", "情绪回落\n(快为优)")


def pooled_regional_neg_series(df: pd.DataFrame, region: str, day_index: pd.DatetimeIndex) -> pd.Series:
    df_p = df[(df["region"] == region) & (~df["official"])].copy()
    if df_p.empty:
        return pd.Series(np.nan, index=day_index)
    df_p["pos"] = df_p["content"].map(lambda c: f1.sentiment_positive_score(c))
    df_p["is_neg"] = (df_p["pos"] <= f1.NEGATIVE_THRESHOLD).astype(int)
    g = df_p.groupby("day").agg(n=("is_neg", "count"), neg=("is_neg", "sum"))
    raw = 100.0 * g["neg"] / g["n"].replace(0, np.nan)
    raw = raw.reindex(day_index)
    return f1.minmax_0_100(raw)


def relief_days(series: pd.Series) -> float:
    v = series.dropna().to_numpy(dtype=float)
    if len(v) < 5:
        return np.nan
    peak_i = int(np.nanargmax(v))
    baseline = np.nanmedian(v)
    for j in range(peak_i, len(v)):
        if v[j] <= baseline:
            return float(j - peak_i)
    return float(len(v) - peak_i)


def main() -> None:
    ap = argparse.ArgumentParser(description="图8 三地官方媒体策略雷达图")
    ap.add_argument("--data-glob", action="append", default=[])
    ap.add_argument("--start", default="2026-04-01")
    ap.add_argument("--end", default="2026-05-31")
    ap.add_argument("--official-list", type=Path, default=Path("analysis_opinion/data/official_media_accounts.txt"))
    ap.add_argument("--official-list-only", action="store_true")
    ap.add_argument("-o", "--output", type=Path, default=Path("analysis_opinion/output/figure8_region_radar.png"))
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
    df["region"] = df["ip_location"].map(vc.classify_region_three)
    if df.empty:
        raise SystemExit("无数据")

    off = df[df["official"]].copy()
    off["info_type"] = off["content"].map(vc.classify_info_type)

    scores: dict[str, list[float]] = {r: [] for r in REGIONS}
    dim1_raw = {}
    dim2_raw = {}
    dim3_raw = {}
    dim4_raw = {}

    for r in REGIONS:
        dim1_raw[r] = float(len(off[off["region"] == r]))
        lags = []
        for d in vc.DISEASES:
            sub = df[(df["region"] == r) & (df["disease"] == d)]
            first_any = sub["day"].min() if not sub.empty else pd.NaT
            fo = off[(off["region"] == r) & (off["disease"] == d)]
            first_off = fo["day"].min() if not fo.empty else pd.NaT
            if pd.notna(first_any) and pd.notna(first_off):
                lags.append((first_off - first_any).days)
        dim2_raw[r] = float(min(lags)) if lags else np.nan

        oreg = off[off["region"] == r]
        if oreg.empty:
            dim3_raw[r] = 0.0
        else:
            dim3_raw[r] = float((oreg["info_type"] == "情感支持类").mean())

        ser = pooled_regional_neg_series(df, r, day_index)
        dim4_raw[r] = relief_days(ser)

    m1 = max(dim1_raw.values()) or 1.0
    for r in REGIONS:
        scores[r].append(100.0 * dim1_raw[r] / m1)

    l2 = [dim2_raw[r] for r in REGIONS if np.isfinite(dim2_raw[r])]
    mx2 = max(l2) if l2 else 1.0
    for r in REGIONS:
        v = dim2_raw[r]
        scores[r].append(100.0 * (1.0 - (v / mx2)) if np.isfinite(v) else 50.0)

    for r in REGIONS:
        scores[r].append(100.0 * (1.0 - dim3_raw[r]))

    l4 = [dim4_raw[r] for r in REGIONS if np.isfinite(dim4_raw[r])]
    mx4 = max(l4) if l4 else 1.0
    for r in REGIONS:
        v = dim4_raw[r]
        scores[r].append(100.0 * (1.0 - (v / mx4)) if np.isfinite(v) else 50.0)

    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    N = len(DIM_LABELS)
    angles = [n / float(N) * 2 * np.pi for n in range(N)]
    angles += angles[:1]

    fig, ax = plt.subplots(figsize=(6, 6), subplot_kw=dict(projection="polar"))
    colors_r = {"北京": "#e74c3c", "上海": "#2980b9", "广东": "#27ae60"}
    for r in REGIONS:
        vals = scores[r] + scores[r][:1]
        ax.plot(angles, vals, "o-", linewidth=2, label=r, color=colors_r[r])
        ax.fill(angles, vals, alpha=0.12, color=colors_r[r])
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(DIM_LABELS, fontsize=8)
    ax.set_ylim(0, 100)
    ax.set_title("图8  三地官方媒体策略对比（雷达，代理指标）", y=1.08)
    ax.legend(loc="upper right", bbox_to_anchor=(1.25, 1.1))
    fig.tight_layout()
    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    pd.DataFrame(scores, index=list(DIM_LABELS)).T.to_csv(
        out.with_name("figure8_radar_scores.csv"), encoding="utf-8-sig"
    )
    print(f"已保存: {out}")


if __name__ == "__main__":
    main()
