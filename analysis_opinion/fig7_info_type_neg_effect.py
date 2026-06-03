#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""图7：四类官方信息对次日情绪变化（关键词规则）。"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import fig1_three_disease_timeline as f1
import opinion_viz_common as vc


def main() -> None:
    ap = argparse.ArgumentParser(description="图7 信息类型对负面情绪影响")
    ap.add_argument("--data-glob", action="append", default=[])
    ap.add_argument("--start", default="2026-04-01")
    ap.add_argument("--end", default="2026-05-31")
    ap.add_argument("--official-list", type=Path, default=Path("analysis_opinion/data/official_media_accounts.txt"))
    ap.add_argument("--official-list-only", action="store_true")
    ap.add_argument("-o", "--output", type=Path, default=Path("analysis_opinion/output/figure7_info_type_neg_effect.png"))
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
    off = df[df["official"]].copy()
    off["info_type"] = off["content"].map(vc.classify_info_type)

    deltas: dict[tuple[str, str], list[float]] = {}
    for d in vc.DISEASES:
        s = neg_norm[d]
        dnext = s.shift(-1) - s
        for it in vc.INFO_ORDER:
            days = off[(off["disease"] == d) & (off["info_type"] == it)]["day"].unique()
            vals = []
            for day in days:
                if day not in s.index:
                    continue
                try:
                    v = float(dnext.loc[day])
                except Exception:
                    continue
                if np.isfinite(v):
                    vals.append(v)
            deltas[(d, it)] = vals

    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    x = np.arange(len(vc.INFO_ORDER))
    w = 0.24
    fig, ax = plt.subplots(figsize=(10, 5))
    for i, d in enumerate(vc.DISEASES):
        means = []
        for it in vc.INFO_ORDER:
            vals = deltas.get((d, it), [])
            means.append(float(np.nanmean(vals)) if vals else float("nan"))
        means_clean = [0.0 if not np.isfinite(m) else m for m in means]
        ax.bar(x + (i - 1) * w, means_clean, w, label=d, color=vc.COLORS[d], edgecolor="white", linewidth=0.5)
    ax.axhline(0, color="#7f8c8d", linewidth=0.9)
    ax.set_xticks(x)
    ax.set_xticklabels(vc.INFO_ORDER, rotation=12, ha="right")
    ax.set_ylabel("平均情绪变化量（次日−当日，0–100 指数）")
    ax.set_title("图7  不同信息类型对负面情绪的影响（官方有该类发帖之日）")
    ax.legend(title="疾病")
    ax.grid(True, axis="y", alpha=0.25)
    fig.tight_layout()
    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)

    rows = []
    for d in vc.DISEASES:
        for it in vc.INFO_ORDER:
            v = deltas.get((d, it), [])
            rows.append({"disease": d, "info_type": it, "mean_delta_next_day": float(np.nanmean(v)) if v else np.nan, "n_days": len(v)})
    pd.DataFrame(rows).to_csv(out.with_name("figure7_info_type_effect.csv"), index=False, encoding="utf-8-sig")
    print(f"已保存: {out}")


if __name__ == "__main__":
    main()
