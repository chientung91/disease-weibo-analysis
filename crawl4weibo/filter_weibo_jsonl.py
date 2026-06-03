#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从 MediaCrawler 微博 contents 的 jsonl 中筛选：发帖时间在 [start,end] 且 ip_location 命中指定地域子串。
输出新的 jsonl（不覆盖源文件），并打印条数统计。

示例：
  python crawl4weibo/filter_weibo_jsonl.py \\
    --glob "MediaCrawler/data/weibo/jsonl/search_contents*.jsonl" \\
    --out-dir crawl4weibo/data_filtered/flu_hanta \\
    --start 2025-11-01 --end 2026-05-01 \\
    --regions 北京,上海,广东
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
    ap = argparse.ArgumentParser(description="按时间与 IP 属地筛选微博 contents jsonl")
    ap.add_argument("--glob", required=True, help="jsonl 文件 glob，相对项目根或绝对路径")
    ap.add_argument("--out-dir", type=Path, required=True, help="输出目录（将写 filtered_contents.jsonl）")
    ap.add_argument("--start", default="2025-11-01", help="起始日期（含），上海时区日界")
    ap.add_argument("--end", default="2026-05-01", help="结束日期（含），上海时区日界")
    ap.add_argument(
        "--regions",
        default="北京,上海,广东",
        help="逗号分隔，ip_location 包含任一则保留",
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
    end = (
        pd.Timestamp(args.end, tz="Asia/Shanghai")
        .replace(hour=23, minute=59, second=59, microsecond=999999)
        .tz_convert("UTC")
    )
    regs = [r.strip() for r in args.regions.split(",") if r.strip()]

    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    out_fp = out_dir / "filtered_contents.jsonl"

    n_in, n_out = 0, 0
    with out_fp.open("w", encoding="utf-8") as out:
        for row in iter_lines(paths):
            n_in += 1
            ts = parse_ts(row)
            if ts is None or ts < start or ts > end:
                continue
            ip = str(row.get("ip_location") or "")
            if not any(r in ip for r in regs):
                continue
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            n_out += 1

    print(f"读取约 {n_in} 行（跨 {len(paths)} 个文件），写出 {n_out} 条 -> {out_fp}")


if __name__ == "__main__":
    main()
