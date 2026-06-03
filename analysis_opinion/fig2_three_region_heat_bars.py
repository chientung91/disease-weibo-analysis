#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
图2：三地舆情热度分布
- 横轴：北京、上海、广东（按 ip_location 归类；仅统计能归入三地的帖子）
- 纵轴：累积发帖总量
- 分组柱状图：每个地区下甲流 / 乙流 / 汉坦三根并排柱子

默认时间窗与数据 glob 与图1脚本一致，便于同一批样本对比。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# 与图1同目录运行：python3 analysis_opinion/fig2_three_region_heat_bars.py
import fig1_three_disease_timeline as f1

REGIONS: Tuple[str, ...] = ("北京", "上海", "广东")


def classify_region(ip_raw: Any) -> Optional[str]:
    """将微博 ip_location 归到三地之一；无法识别则 None。"""
    ip = str(ip_raw or "").strip().replace("发布于 ", "")
    if not ip:
        return None
    if "北京" in ip:
        return "北京"
    if "上海" in ip:
        return "上海"
    if "广东" in ip:
        return "广东"
    # 常见广东省内城市（接口有时只显示市名）
    gd_cities = (
        "广州",
        "深圳",
        "珠海",
        "佛山",
        "东莞",
        "中山",
        "惠州",
        "江门",
        "湛江",
        "茂名",
        "肇庆",
        "汕头",
        "韶关",
        "清远",
        "梅州",
        "河源",
        "阳江",
        "潮州",
        "揭阳",
        "汕尾",
        "云浮",
    )
    if ip in gd_cities or any(ip.startswith(c) for c in gd_cities):
        return "广东"
    return None


def main() -> None:
    ap = argparse.ArgumentParser(description="图2 三地舆情热度分布（分组柱状）")
    ap.add_argument(
        "--data-glob",
        action="append",
        default=[],
        help="jsonl glob，可多次指定",
    )
    ap.add_argument("--start", default="2026-04-01", help="含当日，上海时区")
    ap.add_argument("--end", default="2026-05-31", help="含当日，上海时区")
    ap.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("analysis_opinion/output/figure2_three_region_heat_bars.png"),
    )
    args = ap.parse_args()

    globs = args.data_glob or [
        "crawl4weibo/data_raw/**/*.jsonl",
        "MediaCrawler/data/weibo/jsonl/*.jsonl",
    ]
    start_cn = pd.Timestamp(args.start, tz="Asia/Shanghai").normalize()
    end_day = pd.Timestamp(args.end, tz="Asia/Shanghai").normalize()

    rows: List[Dict[str, Any]] = []
    for row in f1.iter_jsonl_rows(globs):
        ts = f1.parse_create_ts(row)
        if ts is None:
            continue
        day = ts.tz_convert("Asia/Shanghai").normalize()
        if day < start_cn or day > end_day:
            continue
        disease = f1.classify_disease(row)
        if disease is None:
            continue
        region = classify_region(row.get("ip_location"))
        if region is None:
            continue
        nid = str(row.get("note_id") or "")
        rows.append({"region": region, "disease": disease, "note_id": nid})

    if not rows:
        raise SystemExit("未读取到可归入北京/上海/广东的帖子，请检查数据与时间窗。")

    df = pd.DataFrame(rows)
    if df["note_id"].str.len().gt(0).any():
        df = df.drop_duplicates(subset=["note_id"])

    g = df.groupby(["region", "disease"], as_index=False).size()
    g = g.rename(columns={"size": "n_posts"})
    pivot = g.pivot(index="region", columns="disease", values="n_posts").reindex(index=list(REGIONS))
    pivot = pivot.reindex(columns=list(f1.DISEASES)).fillna(0).astype(int)

    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    x = np.arange(len(REGIONS))
    width = 0.24
    offsets = (-width, 0.0, width)

    fig, ax = plt.subplots(figsize=(9, 5.5))
    for i, d in enumerate(f1.DISEASES):
        heights = [int(pivot.loc[r, d]) for r in REGIONS]
        bars = ax.bar(
            x + offsets[i],
            heights,
            width,
            label=d,
            color=f1.COLORS[d],
            edgecolor="white",
            linewidth=0.6,
        )
        for b, h in zip(bars, heights):
            if h > 0:
                ax.text(
                    b.get_x() + b.get_width() / 2,
                    h,
                    str(h),
                    ha="center",
                    va="bottom",
                    fontsize=8,
                )

    ax.set_xticks(x)
    ax.set_xticklabels(REGIONS)
    ax.set_ylabel("累积发帖量（条）")
    ax.set_title("图2  三地舆情热度分布（北京 / 上海 / 广东）")
    ax.legend(title="疾病", loc="upper right")
    ax.grid(True, axis="y", alpha=0.25)
    ax.set_ylim(0, max(pivot.to_numpy().max() * 1.18, 1))

    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)

    csv_out = out.with_name("figure2_region_disease_counts.csv")
    pivot.to_csv(csv_out, encoding="utf-8-sig")

    n_in = len(df)
    print(f"三地口径下用于作图的帖子数（note_id 去重）: {n_in}")
    print(f"已保存: {out}")
    print(f"已保存: {csv_out}")


if __name__ == "__main__":
    main()
