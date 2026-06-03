#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
图1：三种疾病舆情时间线总览
- 横轴：默认 2026-04-01～2026-05-31（按日历日，上海时区）
- 左轴：每日发帖总量，堆叠面积图（甲流 / 乙流 / 汉坦），含**全部**帖子。
- 右轴：负面情绪指数（各病单独 min–max 到 0–100），**仅基于个人帖**（排除官方媒体/政务等机构账号）；机构判定见脚本内 verified_type 与关键词规则。

情感（仅对个人帖跑 SnowNLP）：积极度 0～1，<=0.4 为负面；按日 raw = 100×当日该病个人帖中负面数/当日该病个人帖总数。
负面情绪曲线：默认对 raw 做 7 日滑动平均（可调），再各病 min–max（全日无帖为 NaN；常数列映射为 50）。
"""

from __future__ import annotations

import argparse
import glob
import json
import re
from pathlib import Path
from typing import Any, Dict, FrozenSet, Iterator, List, Optional, Tuple

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

try:
    from snownlp import SnowNLP
except ImportError as e:  # pragma: no cover
    raise SystemExit("请先安装: pip install -r analysis_opinion/requirements.txt") from e

DISEASES: Tuple[str, ...] = ("甲流", "乙流", "汉坦")
NEGATIVE_THRESHOLD = 0.4  # 情感得分 <= 此值视为负面（SnowNLP 为积极度时）

COLORS = {"甲流": "#e74c3c", "乙流": "#2980b9", "汉坦": "#27ae60"}

# 微博 verified_type 常见：2 政府、3 媒体（以接口为准，可用参数覆盖）
DEFAULT_OFFICIAL_VERIFIED_TYPES: FrozenSet[int] = frozenset({2, 3})

OFFICIAL_PUBLISH_NICK = re.compile(r"^[\u4e00-\u9fff·]{2,14}发布$")

# 无 verified_type 的旧数据：用昵称/认证说明中的强特征兜底（个人橙 V 的 verified_type 一般为 0，不走路径 2）
OFFICIAL_MEDIA_KEYWORDS: Tuple[str, ...] = (
    "新华社",
    "人民日报",
    "人民网",
    "央视网",
    "中央电视台",
    "中央广播电视",
    "央视新闻",
    "央广网",
    "光明日报",
    "经济日报",
    "法治日报",
    "中国日报",
    "科技日报",
    "工人日报",
    "中国青年报",
    "中新社",
    "中新网",
    "融媒体中心",
    "广播电视台",
    "报业集团",
    "日报社",
    "政府新闻办",
    "发布厅",
    "政务微博",
    "长安街知事",
    "澎湃新闻",
    "新京报",
    "南方日报",
    "解放日报",
    "文汇报",
    "浙江日报",
    "北京日报",
    "检察日报",
    "人民法院",
    "人民检察院",
    "公安局",
    "红星新闻",
    "界面新闻",
    "第一财经",
    "财新网",
    "南方都市报",
    "齐鲁晚报",
    "扬子晚报",
    "新闻周刊",
)


def strip_html(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text or "")


def parse_create_ts(row: Dict[str, Any]) -> Optional[pd.Timestamp]:
    v = row.get("create_time")
    if v in (None, "", 0, "0"):
        return None
    try:
        ts = float(v)
        if ts > 1e12:
            ts /= 1000.0
        return pd.to_datetime(ts, unit="s", utc=True)
    except (TypeError, ValueError, OSError):
        return None


def parse_verified_type(row: Dict[str, Any]) -> Optional[int]:
    for key in ("verified_type", "verified_type_ext"):
        v = row.get(key)
        if v in (None, ""):
            continue
        try:
            return int(float(v))
        except (TypeError, ValueError):
            continue
    return None


def is_official_media_account(row: Dict[str, Any], *, official_verified_types: FrozenSet[int]) -> bool:
    """
    判定为「官方媒体 / 政务等机构发声账号」：不参与个人向负面情绪统计。
    优先使用 verified_type；缺字段时用昵称、认证说明关键词兜底。
    """
    vt = parse_verified_type(row)
    if vt == 0:
        return False
    if vt is not None and vt in official_verified_types:
        return True
    nick = str(row.get("nickname") or "").strip()
    reason = str(row.get("verified_reason") or "")
    if OFFICIAL_PUBLISH_NICK.match(nick):
        return True
    blob = f"{nick} {reason}"
    if any(k in blob for k in OFFICIAL_MEDIA_KEYWORDS):
        if vt is None or vt == -1:
            return True
        if vt not in (0,):
            return True
    return False


def classify_disease(row: Dict[str, Any]) -> Optional[str]:
    k = str(row.get("source_keyword") or "").strip()
    if k in DISEASES:
        return k
    text = strip_html(str(row.get("content") or ""))
    for d in DISEASES:
        if d in text:
            return d
    if "出血热" in text or "HFRS" in text or "汉坦病毒" in text:
        return "汉坦"
    if "乙型流感" in text or "乙流" in text:
        return "乙流"
    if "甲型流感" in text or "甲流" in text:
        return "甲流"
    return None


def sentiment_positive_score(text: str) -> float:
    """SnowNLP：越接近 1 越偏积极；失败时返回 0.5 中性。"""
    t = strip_html(text).strip()
    if len(t) < 2:
        return 0.5
    try:
        return float(SnowNLP(t).sentiments)
    except Exception:
        return 0.5


def iter_jsonl_rows(patterns: List[str]) -> Iterator[Dict[str, Any]]:
    seen: set[str] = set()
    for pat in patterns:
        for fp in sorted(glob.glob(pat, recursive=True)):
            if not fp.endswith(".jsonl"):
                continue
            rp = str(Path(fp).resolve())
            if rp in seen:
                continue
            seen.add(rp)
            try:
                with open(fp, "r", encoding="utf-8") as f:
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


def smooth_daily_series(s: pd.Series, window: int, *, center: bool) -> pd.Series:
    """对按日序列做滑动平均；window<=1 表示不平滑。"""
    if window <= 1:
        return s
    return s.rolling(window=window, min_periods=1, center=center).mean()


def minmax_0_100(s: pd.Series) -> pd.Series:
    """每种疾病各自标准化；全 NaN 或常数列给 50。"""
    v = s.astype(float)
    valid = v.dropna()
    if valid.empty:
        return v * np.nan
    lo, hi = float(valid.min()), float(valid.max())
    if hi <= lo:
        return pd.Series(50.0, index=v.index)
    return (v - lo) / (hi - lo) * 100.0


def main() -> None:
    ap = argparse.ArgumentParser(description="图1 三种疾病舆情时间线总览")
    ap.add_argument(
        "--data-glob",
        action="append",
        default=[],
        help="jsonl 路径 glob，可多次指定；默认 crawl4weibo 与 MediaCrawler/weibo",
    )
    ap.add_argument("--start", default="2026-04-01", help="含当日，上海时区日历日")
    ap.add_argument("--end", default="2026-05-31", help="含当日，上海时区日历日")
    ap.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("analysis_opinion/output/figure1_three_disease_timeline.png"),
    )
    ap.add_argument(
        "--neg-smooth-window",
        type=int,
        default=7,
        help="负面情绪：对每日负面占比先做的滑动平均窗口（天），<=1 关闭平滑",
    )
    ap.add_argument(
        "--neg-smooth-trailing",
        action="store_true",
        help="滑动平均仅用过去数据（默认居中窗口，曲线更对称更稳）",
    )
    ap.add_argument(
        "--official-verified-types",
        type=str,
        default="2,3",
        help="判定为机构账号的微博 verified_type 列表（逗号分隔），默认 2=政府 3=媒体；负面情绪排除此类账号",
    )
    ap.add_argument(
        "--neg-include-official",
        action="store_true",
        help="负面情绪仍按全部帖计算（覆盖「仅个人帖」规则，用于对比）",
    )
    args = ap.parse_args()

    _ot: List[int] = []
    for _part in str(args.official_verified_types).split(","):
        _part = _part.strip()
        if not _part:
            continue
        try:
            _ot.append(int(_part))
        except ValueError:
            continue
    official_types: FrozenSet[int] = frozenset(_ot) if _ot else DEFAULT_OFFICIAL_VERIFIED_TYPES

    globs = args.data_glob or [
        "crawl4weibo/data_raw/**/*.jsonl",
        "MediaCrawler/data/weibo/jsonl/*.jsonl",
    ]

    start_cn = pd.Timestamp(args.start, tz="Asia/Shanghai").normalize()
    end_day = pd.Timestamp(args.end, tz="Asia/Shanghai").normalize()
    day_index = pd.date_range(start=start_cn, end=end_day, freq="D", tz="Asia/Shanghai")

    rows: List[Dict[str, Any]] = []
    for row in iter_jsonl_rows(globs):
        ts = parse_create_ts(row)
        if ts is None:
            continue
        ts_cn = ts.tz_convert("Asia/Shanghai")
        day = ts_cn.normalize()
        if day < start_cn or day > end_day:
            continue
        disease = classify_disease(row)
        if disease is None:
            continue
        use_personal_only_neg = not args.neg_include_official
        is_official = (
            is_official_media_account(row, official_verified_types=official_types)
            if use_personal_only_neg
            else False
        )
        is_personal = not is_official if use_personal_only_neg else True

        if is_personal:
            pos = sentiment_positive_score(str(row.get("content") or ""))
            is_neg = 1 if pos <= NEGATIVE_THRESHOLD else 0
        else:
            is_neg = 0

        nid = str(row.get("note_id") or "")
        rows.append(
            {
                "day": day,
                "disease": disease,
                "is_neg": is_neg,
                "note_id": nid,
                "is_personal": is_personal,
                "is_official": is_official,
            }
        )

    if not rows:
        raise SystemExit("未读取到任何符合疾病与时间条件的帖子，请检查 --data-glob 与数据路径。")

    df = pd.DataFrame(rows)
    if "note_id" in df.columns and df["note_id"].str.len().gt(0).any():
        df = df.drop_duplicates(subset=["day", "disease", "note_id"])

    g_all = df.groupby(["day", "disease"], as_index=False).agg(n_posts=("note_id", "count"))
    counts = g_all.pivot(index="day", columns="disease", values="n_posts").reindex(day_index)
    counts = counts.reindex(columns=list(DISEASES)).fillna(0.0)

    g_pcount = (
        df[df["is_personal"]]
        .groupby(["day", "disease"], as_index=False)
        .agg(n_posts=("note_id", "count"))
    )
    counts_personal = g_pcount.pivot(index="day", columns="disease", values="n_posts").reindex(day_index)
    counts_personal = counts_personal.reindex(columns=list(DISEASES)).fillna(0.0)

    df_p = df[df["is_personal"]]
    if df_p.empty:
        raw_pivot = pd.DataFrame(index=day_index, columns=list(DISEASES), dtype=float)
        raw_pivot[:] = np.nan
    else:
        g_p = df_p.groupby(["day", "disease"], as_index=False).agg(
            n_posts=("is_neg", "count"),
            n_neg=("is_neg", "sum"),
        )
        g_p["raw_neg_idx"] = np.where(g_p["n_posts"] > 0, 100.0 * g_p["n_neg"] / g_p["n_posts"], np.nan)
        raw_pivot = g_p.pivot(index="day", columns="disease", values="raw_neg_idx").reindex(day_index)
        raw_pivot = raw_pivot.reindex(columns=list(DISEASES))

    center = not args.neg_smooth_trailing
    raw_smoothed = pd.DataFrame(
        {
            d: smooth_daily_series(raw_pivot[d], args.neg_smooth_window, center=center)
            for d in DISEASES
        }
    )
    neg_norm = pd.DataFrame({d: minmax_0_100(raw_smoothed[d]) for d in DISEASES})

    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    x = counts.index.to_pydatetime()
    y_stack = [counts[d].values for d in DISEASES]

    fig, ax = plt.subplots(figsize=(14, 6))
    ax.stackplot(
        x,
        *y_stack,
        labels=[f"{d} 发帖量" for d in DISEASES],
        colors=[COLORS[d] for d in DISEASES],
        alpha=0.55,
    )
    ax.set_ylabel("每日发帖量（条）", color="#2c3e50")
    title_suffix = (
        "发帖量含全部账号，负面情绪含全部帖"
        if args.neg_include_official
        else "发帖量含全部账号，负面情绪仅个人帖"
    )
    ax.set_title(f"图1  三种疾病舆情时间线总览（2026年4–5月｜{title_suffix}）")
    ax.grid(True, axis="y", alpha=0.25)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
    fig.autofmt_xdate()

    ax2 = ax.twinx()
    for d in DISEASES:
        ax2.plot(
            x,
            neg_norm[d].values,
            color=COLORS[d],
            linewidth=2.2,
            marker="o" if args.neg_smooth_window <= 1 else None,
            markersize=3,
            label=f"{d} 负面情绪指数(0–100)",
        )
    neg_suffix = "（全部帖）" if args.neg_include_official else "（仅个人帖）"
    if args.neg_smooth_window > 1:
        trail = "，尾部窗口" if args.neg_smooth_trailing else "，居中窗口"
        ax2.set_ylabel(
            f"负面情绪指数{neg_suffix}（{args.neg_smooth_window} 日滑动均值{trail}→各病 min–max 0–100）",
            color="#34495e",
        )
    else:
        ax2.set_ylabel(f"负面情绪指数{neg_suffix}（各病 min–max 至 0–100）", color="#34495e")
    ax2.set_ylim(-5, 105)

    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper left", fontsize=8, ncol=2)

    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)

    csv_counts = out.with_name("figure1_daily_counts.csv")
    csv_counts_p = out.with_name("figure1_daily_counts_personal.csv")
    csv_neg = out.with_name("figure1_daily_neg_index.csv")
    csv_neg_raw = out.with_name(
        "figure1_daily_neg_ratio_raw.csv"
        if args.neg_include_official
        else "figure1_daily_neg_ratio_raw_personal.csv"
    )
    counts.to_csv(csv_counts, encoding="utf-8-sig")
    counts_personal.to_csv(csv_counts_p, encoding="utf-8-sig")
    neg_norm.to_csv(csv_neg, encoding="utf-8-sig")
    raw_pivot.to_csv(csv_neg_raw, encoding="utf-8-sig")

    n_official = int(df["is_official"].sum())
    n_personal = int(df["is_personal"].sum())
    print(f"用于作图的帖子数（按 note_id 去重后）: {len(df)}（机构类 {n_official}，个人类 {n_personal}）")
    print(f"已保存: {out}")
    print(f"已保存: {csv_counts}")
    print(f"已保存: {csv_counts_p}（各病每日个人帖条数）")
    print(f"已保存: {csv_neg}")
    print(
        f"已保存: {csv_neg_raw}（"
        + ("全部帖" if args.neg_include_official else "个人帖")
        + "每日原始负面占比×100，未平滑）"
    )


if __name__ == "__main__":
    main()
