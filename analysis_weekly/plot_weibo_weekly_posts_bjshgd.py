#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
微博数据：2026-01-01 起，北京/上海/广东，甲流/乙流/汉坦，按周发帖量趋势图。
"""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Dict, List, Optional

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import pandas as pd

import opinion_weekly_common as wc
import fig1_three_disease_timeline as f1


def load_weibo_rows(globs: List[str], start: str) -> pd.DataFrame:
    start_cn = pd.Timestamp(start, tz="Asia/Shanghai").normalize()
    rows: List[Dict[str, Any]] = []
    for row in f1.iter_jsonl_rows(globs):
        ts = f1.parse_create_ts(row)
        if ts is None:
            continue
        day = ts.tz_convert("Asia/Shanghai").normalize()
        if day < start_cn:
            continue
        region = wc.classify_region(row.get("ip_location"))
        if region is None:
            continue
        disease = f1.classify_disease(row)
        if disease is None:
            continue
        nid = str(row.get("note_id") or "")
        rows.append(
            {
                "week": wc.week_start_monday(day),
                "region": region,
                "disease": disease,
                "note_id": nid,
            }
        )
    df = pd.DataFrame(rows)
    if not df.empty and df["note_id"].str.len().gt(0).any():
        df = df.drop_duplicates(subset=["note_id"])
    return df


def main() -> None:
    ap = argparse.ArgumentParser(description="微博北上广三病按周发帖量")
    ap.add_argument("--data-glob", action="append", default=[])
    ap.add_argument("--start", default="2026-01-01")
    ap.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("analysis_weekly/output/weibo_weekly_posts_bjshgd_since2026.png"),
    )
    ap.add_argument(
        "--by-region",
        action="store_true",
        help="额外输出分地区三子图（默认主图为三地合计）",
    )
    args = ap.parse_args()

    globs = args.data_glob or [
        "crawl4weibo/data_raw/**/weibo/jsonl/*.jsonl",
        "MediaCrawler/data/weibo/jsonl/*.jsonl",
    ]
    # 排除小红书路径（glob 可能命中 xhs）
    df = load_weibo_rows(globs, args.start)
    if df.empty:
        raise SystemExit("无符合条件的微博帖，请检查 data-glob 与时间/地域筛选。")

    weeks = wc.ordered_weeks(df)
    end_week = weeks[-1]

    # 三地合计 × 三病
    g_all = df.groupby(["week", "disease"]).size().unstack(fill_value=0).reindex(weeks).fillna(0)
    g_all = g_all.reindex(columns=list(wc.DISEASES)).fillna(0).astype(int)

    # 分地区
    g_reg = (
        df.groupby(["week", "region", "disease"])
        .size()
        .reset_index(name="n")
    )

    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    x = weeks.to_pydatetime()

    fig, ax = plt.subplots(figsize=(12, 5))
    for d in wc.DISEASES:
        ax.plot(x, g_all[d].values, "o-", color=wc.COLORS[d], linewidth=2, markersize=4, label=d)
    ax.set_ylabel("每周发帖量（条）")
    ax.set_title(
        f"微博发帖量按周变化（北京+上海+广东｜甲流/乙流/汉坦｜{args.start} 起）"
    )
    ax.legend(title="疾病", loc="upper left")
    ax.grid(True, axis="y", alpha=0.25)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    fig.autofmt_xdate()
    fig.tight_layout()

    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)

    g_all.to_csv(out.with_name("weibo_weekly_posts_bjshgd_combined.csv"), encoding="utf-8-sig")

    if args.by_region:
        fig2, axes = plt.subplots(3, 1, figsize=(12, 9), sharex=True)
        for ax, r in zip(axes, wc.REGIONS):
            sub = g_reg[g_reg["region"] == r]
            pivot = sub.pivot(index="week", columns="disease", values="n").reindex(weeks).fillna(0)
            pivot = pivot.reindex(columns=list(wc.DISEASES)).fillna(0)
            for d in wc.DISEASES:
                ax.plot(x, pivot[d].values, "o-", color=wc.COLORS[d], linewidth=1.8, label=d)
            ax.set_ylabel(f"{r}\n（条/周）")
            ax.legend(fontsize=8, loc="upper left")
            ax.grid(True, axis="y", alpha=0.25)
        axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
        fig2.autofmt_xdate()
        fig2.suptitle(f"微博按周发帖量（分地区｜{args.start} 起）", fontsize=12, y=1.01)
        fig2.tight_layout()
        out2 = out.with_name("weibo_weekly_posts_bjshgd_by_region.png")
        fig2.savefig(out2, dpi=150, bbox_inches="tight")
        plt.close(fig2)
        print(f"已保存: {out2}")

    pivot_reg = g_reg.pivot_table(
        index=["week", "region"], columns="disease", values="n", aggfunc="sum", fill_value=0
    )
    pivot_reg.to_csv(out.with_name("weibo_weekly_posts_bjshgd_by_region.csv"), encoding="utf-8-sig")

    total = len(df)
    print(f"去重后帖子数: {total}（{args.start} 起，IP 属北京/上海/广东）")
    print(f"周范围: {weeks[0].strftime('%Y-%m-%d')} ~ {end_week.strftime('%Y-%m-%d')}（共 {len(weeks)} 周）")
    print(f"已保存: {out}")
    print(f"已保存: {out.with_name('weibo_weekly_posts_bjshgd_combined.csv')}")


if __name__ == "__main__":
    main()
