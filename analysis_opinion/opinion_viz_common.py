# -*- coding: utf-8 -*-
"""图3–图11 共用：读帖、官方判定、信息类型/情绪/归因关键词、日度个人负面情绪序列。"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, FrozenSet, Iterator, List, Optional, Set, Tuple

import numpy as np
import pandas as pd

import fig1_three_disease_timeline as f1

DISEASES = f1.DISEASES
COLORS = f1.COLORS

INFO_ORDER: Tuple[str, ...] = ("数据通报类", "政策类", "情感支持类", "科普类")

# 关键词互斥：按优先级匹配，未命中归入科普类
INFO_KEYWORDS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    (
        "数据通报类",
        (
            "病例", "确诊", "死亡", "新增", "累计", "例", "通报", "监测数据", "流行病学",
            "阳性", "感染", "发病", "住院", "重症",
        ),
    ),
    (
        "政策类",
        (
            "防控", "措施", "发热门诊", "接种点", "疫苗接种", "指挥部", "卫健委", "通告",
            "公告", "规定", "隔离", "核酸", "封控", "管控", "应急预案",
        ),
    ),
    (
        "情感支持类",
        (
            "加油", "致敬", "坚守", "无私奉献", "医护", "暖心", "感谢", "辛苦了",
            "感动", "英雄", "最美逆行者", "共克时艰",
        ),
    ),
    (
        "科普类",
        (
            "症状", "传播途径", "预防", "疫苗", "洗手", "口罩", "潜伏期", "传染",
            "临床表现", "诊断", "治疗", "流感样", "如何防护", "注意事项",
        ),
    ),
)

EMO_ORDER: Tuple[str, ...] = ("恐惧", "愤怒", "焦虑", "悲伤")
EMO_KEYWORDS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("恐惧", ("恐惧", "害怕", "吓死", "不敢", "要命", "恐怖", "好怕", "会不会死", "完了")),
    ("愤怒", ("愤怒", "气死", "垃圾", "混蛋", "无能", "甩锅", "抗议", "黑心", "骗人")),
    ("焦虑", ("焦虑", "担心", "怎么办", "心慌", "睡不着", "紧张", "不安", "迷茫")),
    ("悲伤", ("难过", "哭", "心疼", "悲剧", "悲哀", "眼泪", "绝望", "无助")),
)

ATTR_ORDER: Tuple[str, ...] = (
    "症状恐惧",
    "医疗资源抱怨",
    "信息缺失焦虑",
    "政府与媒体不信任",
    "社会情绪宣泄",
)
ATTR_KEYWORDS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("症状恐惧", ("症状", "发烧", "高烧", "胸痛", "喘不过气", "咳嗽", "浑身疼", "好怕")),
    ("医疗资源抱怨", ("医院", "床位", "排不上", "挂不到", "一号难求", "挤兑", "看不上病")),
    ("信息缺失焦虑", ("不知道", "没人说", "不透明", "到底", "究竟", "缺乏信息", "说不清")),
    ("政府与媒体不信任", ("不信", "政府", "媒体", "造谣", "隐瞒", "公信力", "甩锅")),
    ("社会情绪宣泄", ("累了", "压力", "摆烂", "烦死了", "无语", "心累", "这世界")),
)


def strip_html(text: str) -> str:
    return f1.strip_html(text)


def load_official_account_file(path: Path) -> Tuple[Set[str], List[str]]:
    """返回 (user_id 集合, 昵称子串列表)。"""
    uids: Set[str] = set()
    nicks: List[str] = []
    if not path.is_file():
        return uids, nicks
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.isdigit():
            uids.add(line)
        else:
            nicks.append(line)
    return uids, nicks


def is_official_account(
    row: Dict[str, Any],
    *,
    list_uids: Set[str],
    list_nick_subs: List[str],
    official_verified_types: FrozenSet[int],
    use_fig1_rules: bool,
) -> bool:
    uid = str(row.get("user_id") or "").strip()
    if uid and uid in list_uids:
        return True
    nick = str(row.get("nickname") or "")
    for sub in list_nick_subs:
        if sub and sub in nick:
            return True
    if use_fig1_rules and f1.is_official_media_account(row, official_verified_types=official_verified_types):
        return True
    return False


def classify_info_type(content: str) -> str:
    t = strip_html(content)
    for label, kws in INFO_KEYWORDS:
        if any(k in t for k in kws):
            return label
    return "科普类"


def classify_emotion_type(content: str) -> str:
    t = strip_html(content)
    for label, kws in EMO_KEYWORDS:
        if any(k in t for k in kws):
            return label
    return "焦虑"


def classify_attribution(content: str) -> str:
    t = strip_html(content)
    for label, kws in ATTR_KEYWORDS:
        if any(k in t for k in kws):
            return label
    return "社会情绪宣泄"


def iter_posts_in_window(
    globs: List[str],
    start_cn: pd.Timestamp,
    end_day: pd.Timestamp,
    *,
    list_path: Path,
    official_verified_types: FrozenSet[int],
    use_fig1_rules: bool,
) -> pd.DataFrame:
    list_uids, list_nicks = load_official_account_file(list_path)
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
        official = is_official_account(
            row,
            list_uids=list_uids,
            list_nick_subs=list_nicks,
            official_verified_types=official_verified_types,
            use_fig1_rules=use_fig1_rules,
        )
        nid = str(row.get("note_id") or "")
        content = str(row.get("content") or "")
        ip = str(row.get("ip_location") or "")
        rows.append(
            {
                "day": day,
                "disease": disease,
                "official": official,
                "note_id": nid,
                "content": content,
                "ip_location": ip,
            }
        )
    df = pd.DataFrame(rows)
    if not df.empty and df["note_id"].str.len().gt(0).any():
        df = df.drop_duplicates(subset=["note_id"])
    return df


def personal_mask(df: pd.DataFrame) -> pd.Series:
    return ~df["official"]


def build_day_index(start_cn: pd.Timestamp, end_day: pd.Timestamp) -> pd.DatetimeIndex:
    return pd.date_range(start=start_cn, end=end_day, freq="D", tz="Asia/Shanghai")


def daily_personal_neg_pivot(
    df: pd.DataFrame,
    day_index: pd.DatetimeIndex,
    *,
    neg_smooth_window: int = 7,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    返回 (raw 负面占比×100 的 pivot, min-max 到 0–100 的 pivot)。
    仅个人帖；情感与图1一致。
    """
    df_p = df[personal_mask(df)].copy()
    if df_p.empty:
        raw = pd.DataFrame(index=day_index, columns=list(DISEASES), dtype=float)
        raw[:] = np.nan
        return raw, raw.copy()

    df_p["pos"] = df_p["content"].map(lambda c: f1.sentiment_positive_score(c))
    df_p["is_neg"] = (df_p["pos"] <= f1.NEGATIVE_THRESHOLD).astype(int)

    g = df_p.groupby(["day", "disease"], as_index=False).agg(
        n_posts=("is_neg", "count"),
        n_neg=("is_neg", "sum"),
    )
    g["raw_neg"] = np.where(g["n_posts"] > 0, 100.0 * g["n_neg"] / g["n_posts"], np.nan)
    raw = g.pivot(index="day", columns="disease", values="raw_neg").reindex(day_index)
    raw = raw.reindex(columns=list(DISEASES))
    center = True
    smoothed = pd.DataFrame(
        {
            d: f1.smooth_daily_series(raw[d], neg_smooth_window, center=center)
            for d in DISEASES
        }
    )
    norm = pd.DataFrame({d: f1.minmax_0_100(smoothed[d]) for d in DISEASES})
    return raw, norm


def daily_official_count_pivot(df: pd.DataFrame, day_index: pd.DatetimeIndex) -> pd.DataFrame:
    dfo = df[df["official"]]
    if dfo.empty:
        out = pd.DataFrame(0, index=day_index, columns=list(DISEASES), dtype=float)
        return out
    g = dfo.groupby(["day", "disease"]).size().reset_index(name="n")
    p = g.pivot(index="day", columns="disease", values="n").reindex(day_index)
    return p.reindex(columns=list(DISEASES)).fillna(0.0)


def pearson_corr(a: np.ndarray, b: np.ndarray) -> float:
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    m = np.isfinite(a) & np.isfinite(b)
    if m.sum() < 3:
        return float("nan")
    a, b = a[m], b[m]
    if a.std() < 1e-9 or b.std() < 1e-9:
        return float("nan")
    return float(np.corrcoef(a, b)[0, 1])


def classify_region_three(ip_raw: Any) -> Optional[str]:
    ip = str(ip_raw or "").strip().replace("发布于 ", "")
    if not ip:
        return None
    if "北京" in ip:
        return "北京"
    if "上海" in ip:
        return "上海"
    if "广东" in ip:
        return "广东"
    gd_cities = (
        "广州", "深圳", "珠海", "佛山", "东莞", "中山", "惠州", "江门", "湛江", "茂名",
        "肇庆", "汕头", "韶关", "清远", "梅州", "河源", "阳江", "潮州", "揭阳", "汕尾", "云浮",
    )
    if ip in gd_cities or any(ip.startswith(c) for c in gd_cities):
        return "广东"
    return None
