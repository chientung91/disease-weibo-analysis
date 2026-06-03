#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
微博数据：按日发帖量（北京/上海/广东 × 甲流/乙流/汉坦）。
默认起点 2026-04-18，输出文件名带日期后缀，不覆盖按周图。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

_ROOT = Path(__file__).resolve().parents[1]
_AP = _ROOT / "analysis_opinion"
if str(_AP) not in sys.path:
    sys.path.insert(0, str(_AP))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import fig1_three_disease_timeline as f1
import opinion_weekly_common as wc


def load_weibo_rows(globs: List[str], start: str, end: Optional[str]) -> pd.DataFrame:
    start_cn = pd.Timestamp(start, tz="Asia/Shanghai").normalize()
    end_cn = (
        pd.Timestamp(end, tz="Asia/Shanghai").normalize()
        if end
        else None
    )
    rows: List[Dict[str, Any]] = []
    for row in f1.iter_jsonl_rows(globs):
        ts = f1.parse_create_ts(row)
        if ts is None:
            continue
        day = ts.tz_convert("Asia/Shanghai").normalize()
        if day < start_cn:
            continue
        if end_cn is not None and day > end_cn:
            continue
        region = wc.classify_region(row.get("ip_location"))
        if region is None:
            continue
        disease = f1.classify_disease(row)
        if disease is None:
            continue
        nid = str(row.get("note_id") or "")
        rows.append(
            {"day": day, "region": region, "disease": disease, "note_id": nid}
        )
    df = pd.DataFrame(rows)
    if not df.empty and df["note_id"].str.len().gt(0).any():
        df = df.drop_duplicates(subset=["note_id"])
    return df


def day_index_range(df: pd.DataFrame) -> pd.DatetimeIndex:
    if df.empty:
        return pd.DatetimeIndex([], tz="Asia/Shanghai")
    lo = df["day"].min()
    hi = df["day"].max()
    return pd.date_range(lo, hi, freq="D", tz="Asia/Shanghai")


def main() -> None:
    ap = argparse.ArgumentParser(description="微博北上广三病按日发帖量")
    ap.add_argument("--data-glob", action="append", default=[])
    ap.add_argument("--start", default="2026-04-18")
    ap.add_argument("--end", default=None, help="含当日；默认至数据最后一日")
    ap.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("analysis_weekly/output/weibo_daily_posts_bjshgd_since20260418.png"),
    )
    ap.add_argument("--by-region", action="store_true")
    args = ap.parse_args()

    globs = args.data_glob or [
        "crawl4weibo/data_raw/**/weibo/jsonl/*.jsonl",
        "MediaCrawler/data/weibo/jsonl/*.jsonl",
    ]
    df = load_weibo_rows(globs, args.start, args.end)
    if df.empty:
        raise SystemExit("无符合条件的微博帖，请检查 data-glob 与时间/地域筛选。")

    days = day_index_range(df)
    tag = pd.Timestamp(args.start, tz="Asia/Shanghai").strftime("%Y%m%d")

    g_all = (
        df.groupby(["day", "disease"])
        .size()
        .unstack(fill_value=0)
        .reindex(days)
        .fillna(0)
        .reindex(columns=list(wc.DISEASES))
        .fillna(0)
        .astype(int)
    )
    g_reg = df.groupby(["day", "region", "disease"]).size().reset_index(name="n")

    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    x = days.to_pydatetime()

    fig, ax = plt.subplots(figsize=(13, 5))
    for d in wc.DISEASES:
        ax.plot(x, g_all[d].values, "-", color=wc.COLORS[d], linewidth=1.5, alpha=0.9, label=d)
        ax.scatter(x, g_all[d].values, color=wc.COLORS[d], s=12, zorder=3)
    ax.set_ylabel("每日发帖量（条）")
    ax.set_title(
        f"微博发帖量按日变化（北京+上海+广东｜甲流/乙流/汉坦｜{args.start} 起）"
    )
    ax.legend(title="疾病", loc="upper left")
    ax.grid(True, axis="y", alpha=0.25)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO, interval=1))
    fig.autofmt_xdate()
    fig.tight_layout()

    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)

    csv_combined = out.parent / f"weibo_daily_posts_bjshgd_combined_{tag}.csv"
    g_all.to_csv(csv_combined, encoding="utf-8-sig")

    if args.by_region:
        fig2, axes = plt.subplots(3, 1, figsize=(13, 9), sharex=True)
        for ax, r in zip(axes, wc.REGIONS):
            sub = g_reg[g_reg["region"] == r]
            pivot = sub.pivot(index="day", columns="disease", values="n").reindex(days).fillna(0)
            pivot = pivot.reindex(columns=list(wc.DISEASES)).fillna(0)
            for d in wc.DISEASES:
                ax.plot(x, pivot[d].values, "-", color=wc.COLORS[d], linewidth=1.2, label=d)
                ax.scatter(x, pivot[d].values, color=wc.COLORS[d], s=10, zorder=3)
            ax.set_ylabel(f"{r}\n（条/日）")
            ax.legend(fontsize=8, loc="upper left")
            ax.grid(True, axis="y", alpha=0.25)
        axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
        fig2.autofmt_xdate()
        fig2.suptitle(f"微博按日发帖量（分地区｜{args.start} 起）", fontsize=12, y=1.01)
        fig2.tight_layout()
        out2 = out.parent / f"weibo_daily_posts_bjshgd_by_region_{tag}.png"
        fig2.savefig(out2, dpi=150, bbox_inches="tight")
        plt.close(fig2)
        csv_reg = out.parent / f"weibo_daily_posts_bjshgd_by_region_{tag}.csv"
        g_reg.pivot_table(
            index=["day", "region"], columns="disease", values="n", aggfunc="sum", fill_value=0
        ).to_csv(csv_reg, encoding="utf-8-sig")
        print(f"已保存: {out2}")
        print(f"已保存: {csv_reg}")

    total = len(df)
    print(f"去重后帖子数: {total}（{args.start} 起，IP 属北京/上海/广东）")
    print(f"日范围: {days[0].strftime('%Y-%m-%d')} ~ {days[-1].strftime('%Y-%m-%d')}（共 {len(days)} 天）")
    print(f"已保存: {out}")
    print(f"已保存: {csv_combined}")


if __name__ == "__main__":
    main()
