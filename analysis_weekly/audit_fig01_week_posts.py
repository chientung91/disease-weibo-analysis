#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
周帖审核导出（与图1 右轴一致：每周负面帖占比 %，不做周间 min-max）。

用法：
  # 列出各周、各病的帖数与负面占比（与图1 一致）
  python3 analysis_weekly/audit_fig01_week_posts.py --list-weeks

  # 导出某周、某病全部帖（默认最后一周）
  python3 analysis_weekly/audit_fig01_week_posts.py --disease 甲流 --last-week

  python3 analysis_weekly/audit_fig01_week_posts.py --disease 乙流 --week-index 3

  # 导出该病在整个研究窗内所有周的帖（大 CSV，便于批量人工审核）
  python3 analysis_weekly/audit_fig01_week_posts.py --disease 甲流 --all-weeks
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import pandas as pd

import opinion_weekly_common as wc


def strip_for_csv(s: str, max_len: int = 2000) -> str:
    s = re.sub(r"[\r\n]+", " ", str(s or ""))
    if len(s) > max_len:
        return s[: max_len - 3] + "..."
    return s


def main() -> None:
    ap = argparse.ArgumentParser(description="周帖审核：列表或导出 CSV")
    ap.add_argument("--data-glob", action="append", default=[])
    ap.add_argument("--start", default="2026-04-01")
    ap.add_argument("--end", default="2026-05-31")
    ap.add_argument("--disease", default="甲流", choices=list(wc.DISEASES))
    ap.add_argument("--last-week", action="store_true")
    ap.add_argument("--week-index", type=int, default=None)
    ap.add_argument("--list-weeks", action="store_true", help="打印各周各病帖数与负面占比表后退出")
    ap.add_argument("--all-weeks", action="store_true", help="导出该病所有周帖子至一个 CSV")
    ap.add_argument("-o", "--output", type=Path, default=None)
    args = ap.parse_args()
    globs = args.data_glob or ["crawl4weibo/data_raw/**/*.jsonl", "MediaCrawler/data/weibo/jsonl/*.jsonl"]
    df = wc.load_posts(globs, args.start, args.end)
    if df.empty:
        raise SystemExit("无数据")

    weeks = wc.week_index_range(df)
    if weeks.empty:
        raise SystemExit("无周序列")

    neg_pct = wc.weekly_neg_pct_pivot(df, weeks)

    if args.list_weeks:
        print("week_index\tweek_start\t疾病\t帖子数\t负面帖数\t负面帖占比%")
        for wi, w in enumerate(weeks):
            sub = df[df["week"] == w]
            for d in wc.DISEASES:
                sd = sub[sub["disease"] == d]
                n = len(sd)
                nn = int(sd["is_neg"].sum()) if n else 0
                p = neg_pct.loc[w, d]
                ps = f"{p:.2f}" if pd.notna(p) else ""
                print(f"{wi}\t{w.strftime('%Y-%m-%d')}\t{d}\t{n}\t{nn}\t{ps}")
        return

    if args.all_weeks:
        d = args.disease
        sub = df[df["disease"] == d].copy()
        sub = sub.sort_values(["week", "day", "note_id"])
        sub["week_index"] = sub["week"].map({w: i for i, w in enumerate(weeks)})
        sub["weekly_neg_pct_disease"] = sub["week"].map(lambda w: neg_pct.loc[w, d] if w in neg_pct.index else float("nan"))
        out = args.output or Path(f"analysis_weekly/output/audit_allweeks_posts_{d}.csv")
        out = out.resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        ex = sub.assign(
            snowlp_positive=sub["pos"].round(4),
            is_negative=sub["is_neg"],
            content_short=sub["content"].map(lambda t: strip_for_csv(t, 3000)),
        )[
            [
                "week",
                "week_index",
                "weekly_neg_pct_disease",
                "day",
                "note_id",
                "snowlp_positive",
                "is_negative",
                "content_short",
            ]
        ]
        ex.to_csv(out, index=False, encoding="utf-8-sig")
        print(f"已导出 {len(ex)} 条（{d} 全周）至:\n  {out}")
        return

    if args.last_week:
        wk = weeks[-1]
        wi = len(weeks) - 1
    elif args.week_index is not None:
        if args.week_index < 0 or args.week_index >= len(weeks):
            raise SystemExit(f"--week-index 须在 0～{len(weeks)-1} 之间")
        wk = weeks[args.week_index]
        wi = args.week_index
    else:
        raise SystemExit("请使用 --list-weeks，或 --all-weeks，或 (--last-week | --week-index N)")

    d = args.disease
    sub = df[(df["week"] == wk) & (df["disease"] == d)].copy()
    sub = sub.sort_values(["day", "note_id"])
    raw_this = float(neg_pct.loc[wk, d]) if len(sub) else float("nan")

    out = args.output
    if out is None:
        tag = wk.strftime("%Y-%m-%d")
        out = Path(f"analysis_weekly/output/audit_fig01_week_posts_{d}_{tag}.csv")
    out = out.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    export = sub.assign(
        week_start=wk,
        week_index_in_fig1=wi,
        weekly_neg_pct_disease=raw_this,
        snowlp_positive=sub["pos"].round(4),
        is_negative=sub["is_neg"],
        content_short=sub["content"].map(lambda t: strip_for_csv(t, 3000)),
    )[
        [
            "week_start",
            "week_index_in_fig1",
            "weekly_neg_pct_disease",
            "day",
            "note_id",
            "snowlp_positive",
            "is_negative",
            "content_short",
        ]
    ]
    export.to_csv(out, index=False, encoding="utf-8-sig")

    n_tot = len(sub)
    n_neg = int(sub["is_neg"].sum())
    print("=== 周帖审核（与图1 右轴：负面帖占比 %）===")
    print(f"周序号: {wi}  周起始: {wk}  疾病: {d}")
    print(f"当周帖数: {n_tot}，判为负面: {n_neg}，当周该病负面帖占比: {raw_this:.2f}%")
    print(f"\n已导出 {n_tot} 条至:\n  {out}")


if __name__ == "__main__":
    main()
