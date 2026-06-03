# -*- coding: utf-8 -*-
"""按周分析共用：加载帖子、周界、地区、信息缺失焦虑、问句类型、行动词、情绪与归因（关键词规则）。"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

_ROOT = Path(__file__).resolve().parents[1]
_AP = _ROOT / "analysis_opinion"
if str(_AP) not in sys.path:
    sys.path.insert(0, str(_AP))
import fig1_three_disease_timeline as f1

DISEASES = f1.DISEASES
COLORS = f1.COLORS
NEG_TH = f1.NEGATIVE_THRESHOLD

REGIONS: Tuple[str, ...] = ("北京", "上海", "广东")

# 信息缺失焦虑（关键词；大模型复核需自行接入）
INFO_ANXIETY_PHRASES: Tuple[str, ...] = (
    "不知道",
    "有没有人知道",
    "有没有人告诉我",
    "这个病到底严不严重",
    "严不严重",
    "到底严不严重",
    "怎么预防",
    "如何预防",
    "会传染吗",
    "传染吗",
    "会不会传染",
    "不清楚",
    "究竟",
    "没人说",
    "没有信息",
    "不了解",
    "求科普",
    "到底怎么回事",
)

# 问句识别
_Q_MARK = re.compile(r"[?？]")
_Q_PARTICLES = (
    "吗",
    "呢",
    "么",
    "什么",
    "怎么",
    "如何",
    "多少",
    "是不是",
    "要不要",
    "该不该",
    "能不能",
    "会不会",
    "为啥",
    "为什么",
    "为何",
)

# 问题类型（互斥：按顺序优先匹配）
QUESTION_CATS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("症状识别", ("症状", "发烧", "咳嗽", "头疼", "浑身", "是不是甲流", "是不是流感", "分辨", "区分")),
    ("治疗用药", ("吃药", "用药", "奥司他韦", "玛巴洛沙韦", "输液", "处方", "剂量", "治疗")),
    ("预防措施", ("预防", "口罩", "洗手", "消毒", "通风", "距离", "防护")),
    ("疫苗获取", ("疫苗", "接种", "哪打", "预约", "加强针", "流感疫苗")),
    ("政府政策", ("政策", "政府", "卫健委", "指挥部", "通知", "公告", "规定", "管控")),
    ("疾病严重性", ("严重吗", "致命", "死亡", "危险", "后遗症", "会不会死", "多严重")),
)

ACTION_PHRASES: Tuple[str, ...] = (
    "打了疫苗",
    "接种疫苗",
    "戴口罩",
    "戴了口罩",
    "体温计",
    "囤了药",
    "囤药",
    "发热门诊",
    "勤洗手",
    "洗手",
    "通风",
    "保持通风",
    "奥司他韦",
    "玛巴洛沙韦",
    "做核酸",
)

EMO_TYPES: Tuple[str, ...] = ("恐惧", "愤怒", "焦虑", "悲伤")
EMO_KW: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("恐惧", ("恐惧", "害怕", "吓", "不敢", "恐怖", "好怕", "会不会死")),
    ("愤怒", ("愤怒", "气死", "垃圾", "混蛋", "抗议", "甩锅", "骗人")),
    ("焦虑", ("焦虑", "担心", "怎么办", "心慌", "睡不着", "紧张", "不安")),
    ("悲伤", ("难过", "哭", "心疼", "悲剧", "绝望", "无助", "悲哀")),
)

ATTR_TYPES: Tuple[str, ...] = (
    "症状恐惧",
    "医疗资源抱怨",
    "信息缺失焦虑",
    "政府与媒体不信任",
    "社会情绪宣泄",
)
ATTR_KW: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("症状恐惧", ("症状", "发烧", "胸痛", "喘不过气", "咳嗽", "好怕")),
    ("医疗资源抱怨", ("医院", "床位", "排不上", "挂不到", "挤兑", "看不上病")),
    ("信息缺失焦虑", INFO_ANXIETY_PHRASES),
    ("政府与媒体不信任", ("不信", "政府", "媒体", "造谣", "隐瞒", "公信力")),
    ("社会情绪宣泄", ("累了", "压力", "摆烂", "烦死了", "无语", "心累")),
)


def strip_html(text: str) -> str:
    return f1.strip_html(text)


def week_start_monday(ts: pd.Timestamp) -> pd.Timestamp:
    ts = ts.tz_convert("Asia/Shanghai").normalize()
    return (ts - pd.to_timedelta(int(ts.weekday()), unit="D")).normalize()


def classify_region(ip_raw: Any) -> Optional[str]:
    ip = str(ip_raw or "").strip().replace("发布于 ", "")
    if not ip:
        return None
    if "北京" in ip:
        return "北京"
    if "上海" in ip:
        return "上海"
    if "广东" in ip:
        return "广东"
    gd = (
        "广州", "深圳", "珠海", "佛山", "东莞", "中山", "惠州", "江门", "湛江", "茂名",
        "肇庆", "汕头", "韶关", "清远", "梅州", "河源", "阳江", "潮州", "揭阳", "汕尾", "云浮",
    )
    if ip in gd or any(ip.startswith(c) for c in gd):
        return "广东"
    return None


def is_info_anxiety(text: str) -> bool:
    t = strip_html(text)
    return any(p in t for p in INFO_ANXIETY_PHRASES)


def is_question_post(text: str) -> bool:
    t = strip_html(text)
    if _Q_MARK.search(t):
        return True
    return any(p in t for p in _Q_PARTICLES)


def classify_question_category(text: str) -> Optional[str]:
    if not is_question_post(text):
        return None
    t = strip_html(text)
    for lab, kws in QUESTION_CATS:
        if any(k in t for k in kws):
            return lab
    return "症状识别"


def is_action_oriented(text: str) -> bool:
    t = strip_html(text)
    return any(p in t for p in ACTION_PHRASES)


def classify_emotion(text: str) -> str:
    t = strip_html(text)
    for lab, kws in EMO_KW:
        if any(k in t for k in kws):
            return lab
    return "焦虑"


def classify_attribution(text: str) -> str:
    t = strip_html(text)
    for lab, kws in ATTR_KW:
        if any(k in t for k in kws):
            return lab
    return "社会情绪宣泄"


def load_posts(
    globs: List[str],
    start: str,
    end: str,
) -> pd.DataFrame:
    start_cn = pd.Timestamp(start, tz="Asia/Shanghai").normalize()
    end_day = pd.Timestamp(end, tz="Asia/Shanghai").normalize()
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
        content = str(row.get("content") or "")
        pos = float(f1.sentiment_positive_score(content))
        is_neg = pos <= NEG_TH
        nid = str(row.get("note_id") or "")
        rows.append(
            {
                "day": day,
                "week": week_start_monday(day),
                "disease": disease,
                "content": content,
                "pos": pos,
                "is_neg": is_neg,
                "note_id": nid,
                "region": classify_region(row.get("ip_location")),
                "info_anxiety": is_info_anxiety(content),
                "action": is_action_oriented(content),
                "qcat": classify_question_category(content),
            }
        )
    df = pd.DataFrame(rows)
    if not df.empty and df["note_id"].str.len().gt(0).any():
        df = df.drop_duplicates(subset=["note_id"])
    return df


def minmax_0_100(s: pd.Series) -> pd.Series:
    return f1.minmax_0_100(s.astype(float))


def weekly_neg_pct_pivot(df: pd.DataFrame, weeks: pd.DatetimeIndex) -> pd.DataFrame:
    """
    每周 × 每种疾病：负面帖占比（%）= 当周该病负面帖数 / 当周该病总帖 × 100。
    绝对刻度 0–100，不在周与周之间做 min-max（与图1 右轴新定义一致）。
    """
    raw = pd.DataFrame(index=weeks, columns=list(DISEASES), dtype=float)
    for w in weeks:
        sub = df[df["week"] == w]
        for d in DISEASES:
            sd = sub[sub["disease"] == d]
            n = len(sd)
            raw.loc[w, d] = np.nan if n == 0 else 100.0 * sd["is_neg"].sum() / n
    return raw


def ordered_weeks(df: pd.DataFrame) -> pd.DatetimeIndex:
    """数据中实际出现的周起始（周一 00:00 上海），升序。"""
    if df.empty:
        return pd.DatetimeIndex([], tz="Asia/Shanghai")
    u = sorted(df["week"].unique())
    return pd.DatetimeIndex(u, tz="Asia/Shanghai")


def week_index_range(df: pd.DataFrame) -> pd.DatetimeIndex:
    return ordered_weeks(df)


def load_key_events(path: Path) -> List[Tuple[pd.Timestamp, str]]:
    out: List[Tuple[pd.Timestamp, str]] = []
    if not path.is_file():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "|" in line:
            a, b = line.split("|", 1)
        else:
            a, b = line, ""
        try:
            ts = pd.Timestamp(a.strip(), tz="Asia/Shanghai").normalize()
        except Exception:
            continue
        out.append((ts, b.strip()))
    return out
