#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
甲流话题：读取 MediaCrawler 导出的 JSONL（contents），按自然周汇总热度指数，仅统计可识别为北京/上海/广东的记录，并绘制三线图。

爬取步骤（需在本地完成登录，仅供学习研究）：
1. 编辑 MediaCrawler/config/base_config.py：KEYWORDS = "甲流"（或 "流感 甲流" 等）；按需设置 PLATFORM（如 wb 微博、xhs 小红书）。
2. 微博搜索接口往往只能稳定覆盖「近期」结果（常见约近 3 个月），更长时段可换小红书/B 站等多源。
3. 时间窗默认：--preset recent90（近 N 天至今天，见 --recent-days）；或 --preset since2026（2026-01-01 至今天）。仍可用 --start/--end 完全自定义。
4. 在 MediaCrawler 目录执行：uv run main.py --platform wb --lt qrcode --type search

用法：
  pip install -r requirements-analysis.txt
  python influenza_weekly_index.py --data MediaCrawler/data
  默认写出三张图及三份 csv：*_weibo、*_xhs、*_combined（见 --output 说明）。
"""

from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional, Tuple

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

# 仅统计以下省级地域（与需求一致）
ALLOWED_PROVINCES = ("北京", "上海", "广东")

# IP 属地或文案中的地域线索（文案为 ip 为空时的弱补充）
TEXT_REGION_HINTS: List[Tuple[str, str]] = [
    ("北京", "北京"),
    ("上海", "上海"),
    ("广东", "广东"),
    ("广州", "广东"),
    ("深圳", "广东"),
    ("珠海", "广东"),
    ("佛山", "广东"),
    ("东莞", "广东"),
    ("中山", "广东"),
    ("惠州", "广东"),
    ("汕头", "广东"),
    ("湛江", "广东"),
    ("浦东", "上海"),
    ("黄浦", "上海"),
    ("徐汇", "上海"),
    ("闵行", "上海"),
]


def _safe_int(x: Any, default: int = 0) -> int:
    if x is None or x == "":
        return default
    try:
        return int(float(str(x).replace(",", "").strip()))
    except (TypeError, ValueError):
        return default


def parse_publish_ts(row: Dict[str, Any]) -> Optional[pd.Timestamp]:
    """从单条 JSON 记录解析发布时间（UTC 时区归一）。"""
    if "create_time" in row and row["create_time"] not in (None, "", 0, "0"):
        v = row["create_time"]
        try:
            ts = float(v)
            if ts > 1e12:  # 毫秒
                ts /= 1000.0
            return pd.to_datetime(ts, unit="s", utc=True)
        except (TypeError, ValueError, OSError):
            pass

    if "time" in row and row["time"] not in (None, "", 0, "0"):
        v = row["time"]
        try:
            ts = float(v)
            if ts > 1e12:
                ts /= 1000.0
            return pd.to_datetime(ts, unit="s", utc=True)
        except (TypeError, ValueError, OSError):
            pass

    for key in ("create_date_time", "publish_time", "created_time"):
        if row.get(key):
            try:
                return pd.to_datetime(str(row[key]), utc=True)
            except (TypeError, ValueError):
                continue
    return None


def normalize_ip_region(raw: str) -> str:
    if not raw:
        return ""
    s = str(raw).strip()
    s = re.sub(r"^发布于\s*", "", s)
    for p in ALLOWED_PROVINCES:
        if p in s:
            return p
    return ""


def infer_region_from_text(row: Dict[str, Any]) -> str:
    blob = " ".join(
        str(row.get(k) or "")
        for k in ("content", "title", "desc", "nickname", "tag_list")
    )
    for needle, prov in TEXT_REGION_HINTS:
        if needle in blob:
            return prov
    return ""


def detect_region(row: Dict[str, Any]) -> Optional[str]:
    ip = normalize_ip_region(str(row.get("ip_location") or ""))
    if ip in ALLOWED_PROVINCES:
        return ip
    txt = infer_region_from_text(row)
    if txt in ALLOWED_PROVINCES:
        return txt
    return None


def engagement_score(row: Dict[str, Any]) -> float:
    """综合点赞、评论、转发/收藏等构造热度分量（对数缩放，避免头部极端值主导）。"""
    liked = _safe_int(row.get("liked_count"))
    comments = _safe_int(row.get("comments_count") or row.get("comment_count"))
    shared = _safe_int(row.get("shared_count") or row.get("share_count"))
    collected = _safe_int(row.get("collected_count"))
    return (
        math.log1p(liked)
        + 0.6 * math.log1p(comments)
        + 0.4 * math.log1p(shared)
        + 0.2 * math.log1p(collected)
    )


def iter_jsonl_paths(data_dir: Path, extra_samples: List[Path]) -> List[Path]:
    paths: List[Path] = []
    for p in extra_samples:
        if p.is_file():
            paths.append(p)
    if data_dir.is_dir():
        paths.extend(sorted(data_dir.glob("**/jsonl/*contents*.jsonl")))
        paths.extend(sorted(data_dir.glob("**/jsonl/search_contents_*.jsonl")))
    return paths


def infer_jsonl_source(fp: Path) -> str:
    """根据 MediaCrawler 落盘路径判断平台：weibo / xhs / other（其它路径仅计入汇总图）。"""
    lower_parts = [p.lower() for p in fp.parts]
    if "weibo" in lower_parts:
        return "weibo"
    if "xhs" in lower_parts:
        return "xhs"
    return "other"


def load_rows_with_source(paths: List[Path]) -> Iterator[Tuple[str, Dict[str, Any]]]:
    for fp in paths:
        src = infer_jsonl_source(fp)
        try:
            with fp.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        yield src, json.loads(line)
                    except json.JSONDecodeError:
                        continue
        except OSError:
            continue


def build_weekly_frame(
    rows: Iterable[Tuple[str, Dict[str, Any]]],
    start: pd.Timestamp,
    end: pd.Timestamp,
    dedupe_by_note: bool = True,
    source_filter: Optional[str] = None,
) -> pd.DataFrame:
    """source_filter 为 None 时包含全部来源；为 weibo/xhs 时只统计该目录数据。"""
    records: List[Dict[str, Any]] = []
    seen: set[Tuple[str, str, Any, str]] = set()
    for src, row in rows:
        if source_filter is not None and src != source_filter:
            continue
        ts = parse_publish_ts(row)
        if ts is None:
            continue
        if ts < start or ts > end:
            continue
        region = detect_region(row)
        if region is None:
            continue
        ts_cn = ts.tz_convert("Asia/Shanghai").tz_localize(None)
        week_start = ts_cn.to_period("W-MON").start_time.normalize()
        note_id = str(row.get("note_id") or row.get("id") or "").strip()
        if dedupe_by_note and note_id:
            key = (src, note_id, week_start, region)
            if key in seen:
                continue
            seen.add(key)
        records.append(
            {
                "week": week_start,
                "region": region,
                "score": engagement_score(row),
            }
        )
    if not records:
        return pd.DataFrame(columns=["week", "region", "score"])
    df = pd.DataFrame.from_records(records)
    agg = df.groupby(["week", "region"], as_index=False)["score"].sum()
    pivot = agg.pivot(index="week", columns="region", values="score").reindex(columns=list(ALLOWED_PROVINCES))
    pivot = pivot.fillna(0.0)
    weekly_max = float(pivot.to_numpy().max()) if pivot.size else 0.0
    if weekly_max > 0:
        pivot = pivot / weekly_max * 100.0
    pivot = pivot.sort_index()
    return pivot


def plot_curves(
    pivot: pd.DataFrame,
    out_png: Path,
    period_label: str = "",
    chart_label: str = "",
) -> None:
    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    fig, ax = plt.subplots(figsize=(10, 5))
    if pivot.empty:
        ax.text(0.5, 0.5, "无符合时间与地域条件的记录", ha="center", va="center", transform=ax.transAxes)
    else:
        x = pd.to_datetime(pivot.index)
        colors = {"北京": "#2980b9", "上海": "#8e44ad", "广东": "#e74c3c"}
        for col in pivot.columns:
            if col not in pivot:
                continue
            y = pivot[col].values
            if y.max() == 0 and y.min() == 0:
                continue
            ax.plot(x, y, marker="o", linewidth=2, label=col, color=colors.get(str(col), None))

    title = "甲流 — 分地区周度热度指数（北京 / 上海 / 广东）"
    if chart_label:
        title = f"{title}{chart_label}"
    if period_label:
        title = f"{title}\n{period_label}"
    ax.set_title(title)
    ax.set_xlabel("自然周（周一起算，pandas W-MON）")
    ax.set_ylabel("热度指数（相对刻度，峰值周=100）")
    handles, labels = ax.get_legend_handles_labels()
    if labels:
        ax.legend()
    ax.grid(True, alpha=0.3)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m-%d"))
    fig.autofmt_xdate()
    fig.tight_layout()
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=150)
    plt.close(fig)


def _shanghai_day_bounds(days_ago: int) -> Tuple[pd.Timestamp, pd.Timestamp, str]:
    """返回 (start_utc, end_utc, 人类可读区间说明)，近 days_ago 天至上海时区今天末刻。"""
    now_cn = pd.Timestamp.now(tz="Asia/Shanghai")
    end_cn = now_cn.replace(hour=23, minute=59, second=59, microsecond=999999)
    start_cn = (now_cn - pd.Timedelta(days=days_ago)).normalize()
    start = start_cn.tz_convert("UTC")
    end = end_cn.tz_convert("UTC")
    label = f"近{days_ago}天：{start_cn.strftime('%Y-%m-%d')}～{now_cn.strftime('%Y-%m-%d')}（上海时区）"
    return start, end, label


def _since_2026_bounds() -> Tuple[pd.Timestamp, pd.Timestamp, str]:
    now_cn = pd.Timestamp.now(tz="Asia/Shanghai")
    end_cn = now_cn.replace(hour=23, minute=59, second=59, microsecond=999999)
    start_cn = pd.Timestamp("2026-01-01", tz="Asia/Shanghai").normalize()
    if now_cn < start_cn:
        start_cn = now_cn.normalize()
    start = start_cn.tz_convert("UTC")
    end = end_cn.tz_convert("UTC")
    label = f"2026-01-01 起至今天：{start_cn.strftime('%Y-%m-%d')}～{now_cn.strftime('%Y-%m-%d')}（上海时区）"
    return start, end, label


def _output_triplet(base: Path, ext: str) -> Tuple[Path, Path, Path]:
    """由用户给定的 --output 推导出微博 / 小红书 / 汇总 三个文件路径。ext 如 '.png'、'.csv'。"""
    ext = ext if ext.startswith(".") else f".{ext}"
    if base.suffix.lower() in (".png", ".jpg", ".jpeg", ".csv", ".pdf"):
        stem_path = base.with_suffix("")
    else:
        stem_path = base
    parent, name = stem_path.parent, stem_path.name
    return (
        parent / f"{name}_weibo{ext}",
        parent / f"{name}_xhs{ext}",
        parent / f"{name}_combined{ext}",
    )


def main() -> None:
    ap = argparse.ArgumentParser(description="甲流周度地域热度指数（北京、上海、广东）")
    ap.add_argument(
        "--data",
        type=Path,
        default=Path("MediaCrawler/data"),
        help="MediaCrawler 的 data 目录",
    )
    ap.add_argument(
        "--sample",
        type=Path,
        action="append",
        default=[],
        help="额外并入的 jsonl 文件（可多次指定）",
    )
    ap.add_argument(
        "--preset",
        choices=("recent90", "since2026"),
        default="recent90",
        help="时间预设：recent90=近 --recent-days 天至今天；since2026=2026-01-01 至今天",
    )
    ap.add_argument(
        "--recent-days",
        type=int,
        default=90,
        metavar="N",
        help="与 --preset recent90 联用，默认 90（约三个月）",
    )
    ap.add_argument(
        "--start",
        default=None,
        help="自定义起始日期 YYYY-MM-DD（含）；若指定则必须同时指定 --end，且覆盖 --preset",
    )
    ap.add_argument(
        "--end",
        default=None,
        help="自定义结束日期 YYYY-MM-DD（含）；若指定则必须同时指定 --start，且覆盖 --preset",
    )
    ap.add_argument(
        "--no-dedupe",
        action="store_true",
        help="不按 note_id 去重（默认对同一帖同一周只计一次，合并多轮爬取时建议保留去重）",
    )
    ap.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("output/influenza_weekly"),
        help="输出路径前缀：如 output/foo 或 foo.png；将生成 foo_weibo、foo_xhs、foo_combined 的 png 与 csv",
    )
    args = ap.parse_args()

    period_label: str
    if args.start is not None or args.end is not None:
        if args.start is None or args.end is None:
            ap.error("使用自定义窗口时请同时提供 --start 与 --end")
        start = pd.Timestamp(args.start, tz="Asia/Shanghai").tz_convert("UTC")
        end = (
            pd.Timestamp(args.end, tz="Asia/Shanghai")
            .replace(hour=23, minute=59, second=59, microsecond=999999)
            .tz_convert("UTC")
        )
        period_label = f"{args.start}～{args.end}"
    elif args.preset == "since2026":
        start, end, period_label = _since_2026_bounds()
    else:
        start, end, period_label = _shanghai_day_bounds(max(1, args.recent_days))

    paths = iter_jsonl_paths(args.data.resolve(), [p.resolve() for p in args.sample])
    dedupe = not args.no_dedupe
    pivot_weibo = build_weekly_frame(
        load_rows_with_source(paths), start, end, dedupe_by_note=dedupe, source_filter="weibo"
    )
    pivot_xhs = build_weekly_frame(
        load_rows_with_source(paths), start, end, dedupe_by_note=dedupe, source_filter="xhs"
    )
    pivot_combined = build_weekly_frame(
        load_rows_with_source(paths), start, end, dedupe_by_note=dedupe, source_filter=None
    )

    out_base = args.output.resolve()
    png_wb, png_xhs, png_all = _output_triplet(out_base, ".png")
    csv_wb, csv_xhs, csv_all = _output_triplet(out_base, ".csv")

    plot_curves(pivot_weibo, png_wb, period_label=period_label, chart_label="（微博）")
    plot_curves(pivot_xhs, png_xhs, period_label=period_label, chart_label="（小红书）")
    plot_curves(
        pivot_combined,
        png_all,
        period_label=period_label,
        chart_label="（微博+小红书汇总）",
    )

    pivot_weibo.to_csv(csv_wb, encoding="utf-8-sig")
    pivot_xhs.to_csv(csv_xhs, encoding="utf-8-sig")
    pivot_combined.to_csv(csv_all, encoding="utf-8-sig")

    print(f"分析时间范围: {period_label}")
    print(f"已写入图表: {png_wb}")
    print(f"已写入图表: {png_xhs}")
    print(f"已写入图表: {png_all}")
    print(f"已写入周度表: {csv_wb}")
    print(f"已写入周度表: {csv_xhs}")
    print(f"已写入周度表: {csv_all}")
    if pivot_weibo.empty and pivot_xhs.empty and pivot_combined.empty:
        print(
            "提示：未解析到任何记录。请检查：① 时间窗是否覆盖你 jsonl 里的发帖时间；"
            "② 是否多为无 IP 属地帖子（本脚本只计北京/上海/广东）；③ 见 INSTRUCTIONS 增大爬取量。"
        )


if __name__ == "__main__":
    main()
