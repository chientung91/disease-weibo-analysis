#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
多病原微博：按自然周（周一为周界）统计各病发帖量折线。
默认数据：crawl4weibo/data_filtered/multi_disease_weibo_20260519/weibo/filtered_contents.jsonl
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

_ROOT = Path(__file__).resolve().parents[1]
_AW = Path(__file__).resolve().parent
for p in (_AW, _ROOT / "analysis_opinion"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

import fig1_three_disease_timeline as f1
import multi_disease_common as md
import opinion_weekly_common as wc

DEFAULT_JSONL = (
    "crawl4weibo/data_filtered/multi_disease_weibo_20260519/weibo/filtered_contents.jsonl"
)


def load_rows(jsonl: Path, start: str) -> pd.DataFrame:
    start_cn = pd.Timestamp(start, tz="Asia/Shanghai").normalize()
    rows: List[Dict[str, Any]] = []
    pat = str(jsonl.resolve())
    for row in f1.iter_jsonl_rows([pat]):
        ts = f1.parse_create_ts(row)
        if ts is None:
            continue
        day = ts.tz_convert("Asia/Shanghai").normalize()
        if day < start_cn:
            continue
        disease = md.classify_multi_disease(row)
        if disease is None:
            continue
        rows.append(
            {
                "week": wc.week_start_monday(day),
                "disease": disease,
                "note_id": str(row.get("note_id") or ""),
            }
        )
    df = pd.DataFrame(rows)
    if not df.empty and df["note_id"].str.len().gt(0).any():
        df = df.drop_duplicates(subset=["note_id"])
    return df


def main() -> None:
    ap = argparse.ArgumentParser(description="多病原微博按周发帖量")
    ap.add_argument("--jsonl", type=Path, default=Path(DEFAULT_JSONL))
    ap.add_argument("--start", default="2026-04-01")
    ap.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path(
            "analysis_weekly/output/weibo_weekly_posts_multi_disease_since20260401.png"
        ),
    )
    args = ap.parse_args()

    if not args.jsonl.is_file():
        raise SystemExit(f"数据文件不存在: {args.jsonl}")

    df = load_rows(args.jsonl, args.start)
    if df.empty:
        raise SystemExit(f"无 {args.start} 起可归类帖子，请检查 jsonl 与病种规则。")

    weeks = wc.ordered_weeks(df)
    g = df.groupby(["week", "disease"]).size().unstack(fill_value=0).reindex(weeks).fillna(0)
    g = g.reindex(columns=list(md.DISEASES)).fillna(0).astype(int)

    plt.rcParams["font.sans-serif"] = [
        "PingFang SC",
        "Heiti SC",
        "SimHei",
        "Arial Unicode MS",
        "DejaVu Sans",
    ]
    plt.rcParams["axes.unicode_minus"] = False

    x = weeks.to_pydatetime()
    fig, ax = plt.subplots(figsize=(13, 5.5))
    for d in md.DISEASES:
        label = md.LEGEND_LABELS.get(d, d)
        ax.plot(
            x,
            g[d].values,
            "o-",
            color=md.COLORS[d],
            linewidth=2,
            markersize=4,
            label=label,
        )
    ax.set_ylabel("每周发帖量（条）")
    ax.set_xlabel("周起始日（周一，每 7 日为一统计周）")
    ax.set_title(
        f"微博七种病原发帖量按周变化（全国样本｜{args.start} 起）"
    )
    ax.legend(title="疾病", loc="upper left", fontsize=8)
    ax.grid(True, axis="y", alpha=0.25)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m-%d"))
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(interval=2))
    fig.autofmt_xdate(rotation=25)
    fig.tight_layout()

    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)

    csv_path = out.with_name("weibo_weekly_posts_multi_disease_since20260401.csv")
    g.to_csv(csv_path, encoding="utf-8-sig")

    total = len(df)
    by_dis = df.groupby("disease").size().reindex(list(md.DISEASES)).fillna(0).astype(int)
    print(f"数据: {args.jsonl}")
    print(f"去重后帖子数（{args.start} 起）: {total}")
    print("各病帖数:")
    for d in md.DISEASES:
        print(f"  {md.LEGEND_LABELS.get(d, d)}: {by_dis[d]}")
    print(f"周范围: {weeks[0].strftime('%Y-%m-%d')} ~ {weeks[-1].strftime('%Y-%m-%d')}（{len(weeks)} 周）")
    print(f"已保存: {out}")
    print(f"已保存: {csv_path}")


if __name__ == "__main__":
    main()
