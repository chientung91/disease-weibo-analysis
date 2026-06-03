#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""图6：官方日发帖量 vs 个人负面情绪（滞后）皮尔逊相关热力图。"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import fig1_three_disease_timeline as f1
import opinion_viz_common as vc


def main() -> None:
    ap = argparse.ArgumentParser(description="图6 官方发帖与负面情绪滞后相关热力图")
    ap.add_argument("--data-glob", action="append", default=[])
    ap.add_argument("--start", default="2026-04-01")
    ap.add_argument("--end", default="2026-05-31")
    ap.add_argument("--official-list", type=Path, default=Path("analysis_opinion/data/official_media_accounts.txt"))
    ap.add_argument("--official-list-only", action="store_true")
    ap.add_argument("-o", "--output", type=Path, default=Path("analysis_opinion/output/figure6_official_neg_lag_heatmap.png"))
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
    off_cnt = vc.daily_official_count_pivot(df, day_index)

    lags = [0, 1, 2, 3]
    R = np.full((len(vc.DISEASES), len(lags)), np.nan)
    for i, d in enumerate(vc.DISEASES):
        o = off_cnt[d].to_numpy(dtype=float)
        for j, L in enumerate(lags):
            n = neg_norm[d].shift(-L).to_numpy(dtype=float)
            R[i, j] = vc.pearson_corr(o, n)

    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    fig, ax = plt.subplots(figsize=(6.5, 4))
    vmax = 1.0
    im = ax.imshow(R, aspect="auto", cmap="RdBu_r", vmin=-vmax, vmax=vmax, origin="upper")
    ax.set_xticks(range(len(lags)))
    ax.set_xticklabels([f"滞后{L}天" for L in lags])
    ax.set_yticks(range(len(vc.DISEASES)))
    ax.set_yticklabels(list(vc.DISEASES))
    for i in range(R.shape[0]):
        for j in range(R.shape[1]):
            v = R[i, j]
            txt = "" if np.isnan(v) else f"{v:.2f}"
            ax.text(j, i, txt, ha="center", va="center", color="black" if abs(v) < 0.35 else "white", fontsize=9)
    ax.set_title("图6  官方发布量与个人负面情绪滞后相关（皮尔逊 r）")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04, label="r（蓝负相关 / 红正相关）")
    fig.tight_layout()
    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    pd.DataFrame(R, index=list(vc.DISEASES), columns=[f"lag{L}" for L in lags]).to_csv(
        out.with_name("figure6_lag_correlation.csv"), encoding="utf-8-sig"
    )
    print(f"已保存: {out}")


if __name__ == "__main__":
    main()
