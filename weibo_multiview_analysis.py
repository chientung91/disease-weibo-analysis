#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
仅基于微博 contents jsonl：将帖子粗分为「用户自发 / 科普传播 / 新闻报道」三类，
计算周度热度型指数，做类间与历史「北上广」热度指数的相关性；并对用户自发类做简易词典负面情感占比，
与热度指数做滞后相关探索（非严格因果推断，仅供优化指数设计参考）。

规则分类可据样本调参；情感为词典命中强度，非深度学习模型。
"""

from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from influenza_weekly_index import (
    ALLOWED_PROVINCES,
    detect_region,
    engagement_score,
    parse_publish_ts,
)


def strip_html(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text or "")


# 机构 / 通稿 / 报道体 → 新闻
NEWS_NICK_SUBSTR = (
    "日报",
    "晚报",
    "晨报",
    "新闻网",
    "电视台",
    "央视",
    "新华社",
    "中新社",
    "澎湃",
    "新京报",
    "环球网",
    "观察者网",
    "新浪热点",
    "头条新闻",
    "中国新闻周刊",
    "财经网",
    "界面新闻",
    "红星新闻",
    "极目新闻",
    "荔枝新闻",
    "上观新闻",
    "南方都市报",
    "羊城晚报",
    "北京日报",
    "解放日报",
)
NEWS_TEXT_PATTERNS = (
    r"日讯",
    r"本报讯",
    r"记者\s*[\u4e00-\u9fa5]{1,4}",
    r"据新华社",
    r"央视网",
    r"记者从",
    r"发布会上",
    r"通报称",
    r"综合\s*@",
    r"转载请注明",
)

# 科普 / 公卫解读 → 科普（在未被新闻规则命中后判定）
SCIENCE_KEYWORDS = (
    "疾控",
    "卫健委",
    "科普",
    "什么是",
    "如何预防",
    "个人防护",
    "潜伏期",
    "疫苗",
    "接种",
    "指南",
    "症状",
    "感染科",
    "医生提醒",
    "健康提示",
    "一图读懂",
    "大白话",
    "划重点",
    "蚊媒",
    "伊蚊",
    "白纹伊蚊",
)

# 用户自发类负面情感词典（短语优先，避免单字误伤）
NEG_PHRASES = (
    "焦虑",
    "恐慌",
    "害怕",
    "担心死了",
    "担心",
    "绝望",
    "崩溃",
    "受不了",
    "扛不住",
    "太难受",
    "难受死了",
    "气死",
    "气死了",
    "无语",
    "离谱",
    "黑心",
    "害人",
    "完了",
    "完蛋",
    "垃圾",
    "太差",
    "愤怒",
    "大哭",
    "哭死",
    "好累",
    "累死了",
    "不想活了",
    "好可怕",
    "可怕",
    "死亡",
    "死了",
    "会不会死",
    "怎么办啊",
    "完蛋了",
    "太痛苦",
    "痛苦",
    "折磨",
    "吓人",
    "吓死",
)


def classify_post(row: Dict[str, Any]) -> str:
    """
    互斥优先级：新闻 > 科普 > 用户自发。
    说明：边界帖子不可避免存在误判，相关性分析用于观察结构而非绝对标注。
    """
    text = strip_html(str(row.get("content") or ""))
    nick = str(row.get("nickname") or "")
    blob = f"{text} {nick}"

    for pat in NEWS_TEXT_PATTERNS:
        if re.search(pat, text):
            return "news"
    for s in NEWS_NICK_SUBSTR:
        if s in nick:
            return "news"

    hits = sum(1 for k in SCIENCE_KEYWORDS if k in blob)
    if hits >= 2:
        return "science"
    if hits == 1 and len(text) > 80:
        return "science"
    if "疾控" in blob or "卫健委" in blob or "科普中国" in blob:
        return "science"

    return "user"


def neg_sentiment_intensity(text: str) -> float:
    """单帖负面强度：短语命中数经长度归一，约 ∈ [0,1]。"""
    t = strip_html(text)
    if not t:
        return 0.0
    hits = sum(t.count(p) for p in NEG_PHRASES)
    # 长帖允许更多中性讨论，用 sqrt 长度压一下分母
    denom = max(30.0, math.sqrt(len(t)))
    return min(1.0, hits / denom)


def week_start_cn(ts: pd.Timestamp) -> pd.Timestamp:
    ts_cn = ts.tz_convert("Asia/Shanghai").tz_localize(None)
    return ts_cn.to_period("W-MON").start_time.normalize()


def iter_weibo_contents(data_dir: Path) -> Iterator[Dict[str, Any]]:
    roots = [
        data_dir.glob("**/weibo/jsonl/*contents*.jsonl"),
        data_dir.glob("**/weibo/jsonl/search_contents_*.jsonl"),
    ]
    seen: set[Path] = set()
    for g in roots:
        for fp in sorted(g):
            if fp in seen:
                continue
            seen.add(fp)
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


def resolve_time_range(
    preset: str,
    recent_days: int,
    start_s: Optional[str],
    end_s: Optional[str],
) -> Tuple[pd.Timestamp, pd.Timestamp, str]:
    if start_s and end_s:
        start = pd.Timestamp(start_s, tz="Asia/Shanghai").tz_convert("UTC")
        end = (
            pd.Timestamp(end_s, tz="Asia/Shanghai")
            .replace(hour=23, minute=59, second=59, microsecond=999999)
            .tz_convert("UTC")
        )
        return start, end, f"{start_s}～{end_s}"
    now_cn = pd.Timestamp.now(tz="Asia/Shanghai")
    end_cn = now_cn.replace(hour=23, minute=59, second=59, microsecond=999999)
    end = end_cn.tz_convert("UTC")
    if preset == "since2026":
        start_cn = pd.Timestamp("2026-01-01", tz="Asia/Shanghai").normalize()
        if now_cn < start_cn:
            start_cn = now_cn.normalize()
        start = start_cn.tz_convert("UTC")
        label = f"2026-01-01 起～{now_cn.strftime('%Y-%m-%d')}"
        return start, end, label
    start_cn = (now_cn - pd.Timedelta(days=max(1, recent_days))).normalize()
    start = start_cn.tz_convert("UTC")
    label = f"近{recent_days}天～{now_cn.strftime('%Y-%m-%d')}"
    return start, end, label


def build_weekly_tables(
    rows: Iterator[Dict[str, Any]],
    start: pd.Timestamp,
    end: pd.Timestamp,
    regions_only: bool,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    返回:
      weekly_cat: 列 index_user, index_science, index_news（周度加总型得分）
      weekly_extra: heat_ref（北上广或全国，取决于 regions_only）, neg_ratio_user
    """
    rec_cat: List[Dict[str, Any]] = []
    rec_heat: List[Dict[str, Any]] = []
    rec_user_sent: List[Dict[str, Any]] = []

    for row in rows:
        ts = parse_publish_ts(row)
        if ts is None or ts < start or ts > end:
            continue
        if regions_only and detect_region(row) is None:
            continue
        wk = week_start_cn(ts)
        cat = classify_post(row)
        eng = engagement_score(row)
        rec_cat.append({"week": wk, "cat": cat, "eng": eng})

        if regions_only:
            heat_eng = eng  # 已进入北上广子集
        else:
            heat_eng = eng
        rec_heat.append({"week": wk, "heat_eng": heat_eng})

        if cat == "user":
            neg = neg_sentiment_intensity(str(row.get("content") or ""))
            rec_user_sent.append(
                {
                    "week": wk,
                    "eng": eng,
                    "neg_w": eng * neg,
                }
            )

    df_cat = pd.DataFrame(rec_cat)
    if df_cat.empty:
        return pd.DataFrame(), pd.DataFrame()

    pivot = df_cat.pivot_table(index="week", columns="cat", values="eng", aggfunc="sum", fill_value=0.0)
    for c in ("user", "science", "news"):
        if c not in pivot.columns:
            pivot[c] = 0.0
    pivot = pivot[["user", "science", "news"]].sort_index()
    pivot.columns = ["index_user", "index_science", "index_news"]

    dfh = pd.DataFrame(rec_heat).groupby("week", as_index=False)["heat_eng"].sum()
    heat_series = dfh.set_index("week")["heat_eng"].reindex(pivot.index).fillna(0.0)
    extra = pd.DataFrame({"heat_ref": heat_series})

    dfu = pd.DataFrame(rec_user_sent)
    if dfu.empty:
        extra["neg_ratio_user"] = np.nan
        return pivot, extra

    g = dfu.groupby("week", as_index=False).agg(
        neg_w=("neg_w", "sum"),
        eng_u=("eng", "sum"),
    )
    g["neg_ratio_user"] = np.where(g["eng_u"] > 0, g["neg_w"] / g["eng_u"], np.nan)
    nr = g.set_index("week")["neg_ratio_user"].reindex(pivot.index)
    extra["neg_ratio_user"] = nr
    return pivot, extra


def normalize_cols(df: pd.DataFrame, cols: List[str]) -> pd.DataFrame:
    out = df.copy()
    for c in cols:
        if c not in out.columns:
            continue
        mx = float(out[c].max()) if len(out) else 0.0
        if mx > 0:
            out[c + "_n100"] = out[c] / mx * 100.0
        else:
            out[c + "_n100"] = 0.0
    return out


def plot_category_timeseries(
    merged: pd.DataFrame, out: Path, title_suffix: str, heat_label: str
) -> None:
    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    fig, ax = plt.subplots(figsize=(11, 5))
    x = pd.to_datetime(merged.index)
    styles = {
        "index_user_n100": ("#e67e22", "用户自发"),
        "index_science_n100": ("#27ae60", "科普传播"),
        "index_news_n100": ("#2980b9", "新闻报道"),
    }
    for col, (color, lab) in styles.items():
        if col in merged.columns:
            ax.plot(x, merged[col], marker="o", linewidth=2, label=lab, color=color)
    if "heat_ref_n100" in merged.columns and merged["heat_ref_n100"].max() > 0:
        ax.plot(
            x,
            merged["heat_ref_n100"],
            linestyle="--",
            linewidth=1.8,
            color="#7f8c8d",
            label=f"参考热度(归一): {heat_label}",
        )
    ax.set_title(f"微博：三类内容周度指数（归一化）{title_suffix}")
    ax.set_xlabel("周（周一起）")
    ax.set_ylabel("相对指数（各曲线峰值周=100）")
    handles, labels = ax.get_legend_handles_labels()
    if labels:
        ax.legend(loc="upper left", fontsize=9)
    ax.grid(True, alpha=0.3)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m-%d"))
    fig.autofmt_xdate()
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)


def plot_corr_heatmap(corr: pd.DataFrame, out: Path, title: str) -> None:
    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    fig, ax = plt.subplots(figsize=(6, 5))
    im = ax.imshow(corr.values, cmap="RdBu_r", vmin=-1, vmax=1, aspect="auto")
    ax.set_xticks(range(len(corr.columns)))
    ax.set_yticks(range(len(corr.index)))
    ax.set_xticklabels(corr.columns, rotation=35, ha="right")
    ax.set_yticklabels(corr.index)
    for i in range(len(corr.index)):
        for j in range(len(corr.columns)):
            ax.text(j, i, f"{corr.values[i, j]:.2f}", ha="center", va="center", color="black", fontsize=9)
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    ax.set_title(title)
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def plot_neg_and_heat(
    merged: pd.DataFrame, out: Path, title_suffix: str, heat_label: str
) -> None:
    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    fig, axes = plt.subplots(2, 1, figsize=(11, 7), sharex=True)
    x = pd.to_datetime(merged.index)

    ax0 = axes[0]
    if "neg_ratio_user" in merged.columns:
        y = merged["neg_ratio_user"].astype(float)
        ax0.bar(x, y, width=5, color="#c0392b", alpha=0.75, label="用户自发：负面强度/互动(加权)")
    ax0.set_ylabel("负面占比(加权)")
    ax0.set_title(f"用户自发情感与参考热度 {title_suffix}")
    ax0.grid(True, alpha=0.3)
    ax0.legend(loc="upper right", fontsize=8)

    ax1 = axes[1]
    if "heat_ref_n100" in merged.columns:
        ax1.plot(x, merged["heat_ref_n100"], color="#34495e", marker="o", label=f"{heat_label}(归一100)")
    if "index_user_n100" in merged.columns:
        ax1.plot(x, merged["index_user_n100"], color="#e67e22", linestyle="--", marker="s", label="用户自发指数(归一)")
    ax1.set_ylabel("指数")
    ax1.set_xlabel("周（周一起）")
    ax1.legend(loc="upper left", fontsize=8)
    ax1.grid(True, alpha=0.3)
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m-%d"))
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def lag_correlations(
    neg: pd.Series,
    heat: pd.Series,
    max_lag: int,
) -> pd.DataFrame:
    """neg 与 heat 的 Pearson，heat 相对 neg 滞后 lag 周（lag>0 表示热度晚于情绪）。"""
    df = pd.concat([neg.rename("neg"), heat.rename("heat")], axis=1).dropna()
    rows = []
    if len(df) < 5:
        return pd.DataFrame(columns=["lag_weeks", "pearson_r", "p_value", "n"])
    neg_v = df["neg"].values
    heat_v = df["heat"].values
    for lag in range(-max_lag, max_lag + 1):
        if lag == 0:
            x, y = neg_v, heat_v
        elif lag > 0:
            x, y = neg_v[:-lag], heat_v[lag:]
        else:
            k = -lag
            x, y = neg_v[k:], heat_v[:-k]
        if len(x) < 4:
            continue
        r, p = stats.pearsonr(x, y)
        rows.append({"lag_weeks": lag, "pearson_r": r, "p_value": p, "n": len(x)})
    return pd.DataFrame(rows)


def plot_lag_bars(lag_df: pd.DataFrame, out: Path, title: str) -> None:
    if lag_df.empty:
        return
    fig, ax = plt.subplots(figsize=(9, 4))
    colors = ["#c0392b" if r < 0 else "#2980b9" for r in lag_df["pearson_r"]]
    ax.bar(lag_df["lag_weeks"].astype(str), lag_df["pearson_r"], color=colors, alpha=0.85)
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_xlabel("滞后周数（>0：热度晚于情绪；<0：情绪晚于热度）")
    ax.set_ylabel("Pearson r")
    ax.set_title(title)
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description="微博多视角指数与情感/滞后相关分析")
    ap.add_argument("--data", type=Path, default=Path("MediaCrawler/data"), help="含 weibo/jsonl 的 data 根目录")
    ap.add_argument(
        "--no-region-filter",
        action="store_true",
        help="不按北上广过滤参考热度；默认同 influenza：仅北上广帖计入 heat_ref",
    )
    ap.add_argument("--preset", choices=("recent90", "since2026"), default="recent90")
    ap.add_argument("--recent-days", type=int, default=90)
    ap.add_argument("--start", default=None)
    ap.add_argument("--end", default=None)
    ap.add_argument("--max-lag", type=int, default=4, help="滞后相关最大滞后周数")
    ap.add_argument("-o", type=Path, default=Path("output/weibo_multiview"), help="输出文件前缀（目录+前缀名）")
    args = ap.parse_args()

    start, end, label = resolve_time_range(args.preset, args.recent_days, args.start, args.end)
    regions_only = not args.no_region_filter

    out_dir = args.o
    if out_dir.suffix.lower() in (".png", ".csv", ".txt"):
        out_dir = out_dir.with_suffix("")
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    prefix = out_dir

    weekly_cat, weekly_extra = build_weekly_tables(
        iter_weibo_contents(args.data.resolve()),
        start,
        end,
        regions_only=regions_only,
    )
    if weekly_cat.empty:
        print("无微博帖子落入时间窗，请检查 data/weibo/jsonl 与 --start/--end 或 --preset。")
        return

    merged = weekly_cat.join(weekly_extra, how="left")
    merged = normalize_cols(
        merged,
        ["index_user", "index_science", "index_news", "heat_ref"],
    )

    heat_label = "北上广帖互动热度" if regions_only else "全量帖互动热度"

    # --- 相关性（原始周度得分）---
    corr_cols = ["index_user", "index_science", "index_news"]
    if merged["heat_ref"].sum() > 0:
        corr_cols.append("heat_ref")
    corr = merged[corr_cols].corr(method="pearson")
    corr_path = Path(str(prefix) + "_category_corr.csv")
    corr.to_csv(corr_path, encoding="utf-8-sig")

    plot_corr_heatmap(
        corr,
        Path(str(prefix) + "_category_corr_heatmap.png"),
        f"周度指数 Pearson 相关\n{label}",
    )
    plot_category_timeseries(
        merged,
        Path(str(prefix) + "_category_timeseries.png"),
        f"\n{label}",
        heat_label,
    )

    # --- 负面占比 vs 热度：滞后相关 ---
    neg_s = merged["neg_ratio_user"]
    heat_s = merged["heat_ref_n100"] if merged["heat_ref_n100"].max() > 0 else merged["index_user_n100"]
    lag_df = lag_correlations(neg_s, heat_s, max_lag=args.max_lag)
    lag_path = Path(str(prefix) + "_neg_heat_lagcorr.csv")
    lag_df.to_csv(lag_path, index=False, encoding="utf-8-sig")
    plot_lag_bars(
        lag_df,
        Path(str(prefix) + "_neg_heat_lagcorr.png"),
        f"负面情绪占比 vs 热度指数：滞后相关（Pearson）\n{label}",
    )
    plot_neg_and_heat(
        merged,
        Path(str(prefix) + "_neg_and_heat.png"),
        f"\n{label}",
        heat_label,
    )

    merged_out = Path(str(prefix) + "_weekly_merged.csv")
    merged.to_csv(merged_out, encoding="utf-8-sig")

    report = Path(str(prefix) + "_report.txt")
    lines = [
        f"时间范围: {label}",
        f"北上广过滤(原热度): {'是' if regions_only else '否'}",
        "",
        "=== 三类指数与(可选)北上广热度 — Pearson 相关矩阵 ===",
        corr.to_string(),
        "",
        "=== 负面情绪 vs 热度 — 滞后相关（节选 |r| 最大） ===",
    ]
    if not lag_df.empty:
        best = lag_df.reindex(lag_df["pearson_r"].abs().sort_values(ascending=False).index).iloc[0]
        lines.append(lag_df.to_string(index=False))
        lines.append("")
        lines.append(
            f"最强相关: lag={int(best['lag_weeks'])} 周, r={best['pearson_r']:.3f}, p={best['p_value']:.4f}, n={int(best['n'])}"
        )
        lines.append(
            "滞后约定：lag>0 表示在对齐序列中「热度比负面情绪晚 lag 周」；lag<0 表示「负面情绪比热度晚 |lag| 周」。"
            "相关≠因果，周样本少时仅作探索性参考。"
        )
    else:
        lines.append("样本周数不足，未计算滞后相关。")

    report.write_text("\n".join(lines), encoding="utf-8")

    print(f"时间范围: {label}")
    print(f"已写入: {merged_out}")
    print(f"已写入: {corr_path}")
    print(f"已写入: {lag_path}")
    print(f"已写入: {report}")
    print(f"图: {prefix}_category_timeseries.png, _corr_heatmap, _neg_and_heat, _neg_heat_lagcorr.png")


if __name__ == "__main__":
    main()
