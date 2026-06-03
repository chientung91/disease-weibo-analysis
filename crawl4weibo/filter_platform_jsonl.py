#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
按时间与 IP 属地筛选 MediaCrawler 的 contents jsonl（微博 / 小红书）。

微博：create_time（秒）或 create_date_time
小红书：time（一般为毫秒时间戳）

示例：
  python crawl4weibo/filter_platform_jsonl.py \\
    --glob "crawl4weibo/data_raw/flu_hanta_bjshgd_20260519/weibo/jsonl/*.jsonl" \\
    --out crawl4weibo/data_filtered/flu_hanta_bjshgd_20260519/weibo/filtered_contents.jsonl \\
    --start 2026-01-01 --regions 北京,上海,广东
"""

from __future__ import annotations

import argparse
import glob
import json
import re
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

import pandas as pd


def strip_html(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text or "")


def parse_ts(row: Dict[str, Any]) -> Optional[pd.Timestamp]:
    if row.get("create_time") not in (None, "", 0, "0"):
        try:
            ts = float(row["create_time"])
            if ts > 1e12:
                ts /= 1000.0
            return pd.to_datetime(ts, unit="s", utc=True)
        except (TypeError, ValueError, OSError):
            pass
    if row.get("time") not in (None, "", 0, "0"):
        try:
            ts = float(row["time"])
            if ts > 1e12:
                ts /= 1000.0
            return pd.to_datetime(ts, unit="s", utc=True)
        except (TypeError, ValueError, OSError):
            pass
    if row.get("create_date_time"):
        try:
            return pd.to_datetime(str(row["create_date_time"]), utc=True)
        except (TypeError, ValueError):
            pass
    return None


def iter_lines(paths: List[Path]) -> Iterator[Dict[str, Any]]:
    for fp in paths:
        try:
            with fp.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        yield json.loads(line)
                    except json.JSONDecodeError:
                        continue
        except OSError:
            continue


def main() -> None:
    ap = argparse.ArgumentParser(description="按时间与 IP 筛选微博/小红书 jsonl")
    ap.add_argument("--glob", required=True, help="jsonl glob")
    ap.add_argument("--out", type=Path, required=True, help="输出单文件 jsonl 路径")
    ap.add_argument("--start", default="2026-01-01")
    ap.add_argument("--end", default=None, help="结束日期含当天；默认不限制")
    ap.add_argument("--regions", default="北京,上海,广东", help="逗号分隔；与 --all-regions 互斥")
    ap.add_argument(
        "--all-regions",
        action="store_true",
        help="不限地域，仅按时间筛选；保留 ip_location 字段供分析",
    )
    args = ap.parse_args()

    pattern = args.glob
    paths = [Path(p) for p in sorted(glob.glob(pattern, recursive=True))]
    if not paths:
        p = Path(pattern)
        if p.exists() and p.is_file():
            paths = [p]
    if not paths:
        print(f"未找到匹配文件: {pattern}")
        return

    start = pd.Timestamp(args.start, tz="Asia/Shanghai").tz_convert("UTC")
    if args.end:
        end = (
            pd.Timestamp(args.end, tz="Asia/Shanghai")
            .replace(hour=23, minute=59, second=59, microsecond=999999)
            .tz_convert("UTC")
        )
    else:
        end = None

    regs: List[str] = []
    if not args.all_regions:
        regs = [r.strip() for r in args.regions.split(",") if r.strip()]
    out_fp = args.out.resolve()
    out_fp.parent.mkdir(parents=True, exist_ok=True)

    n_in, n_out, n_no_ip = 0, 0, 0
    with out_fp.open("w", encoding="utf-8") as out:
        for row in iter_lines(paths):
            n_in += 1
            ts = parse_ts(row)
            if ts is None or ts < start:
                continue
            if end is not None and ts > end:
                continue
            ip = str(row.get("ip_location") or "").strip()
            if not ip:
                n_no_ip += 1
            if regs and not any(r in ip for r in regs):
                continue
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            n_out += 1

    region_desc = "全国（不限地域）" if args.all_regions else f"地域含 {args.regions}"
    print(f"读取约 {n_in} 行（{len(paths)} 个文件），{region_desc}")
    print(f"写出 {n_out} 条（其中 ip_location 为空 {n_no_ip} 条，字段仍保留）-> {out_fp}")


if __name__ == "__main__":
    main()
