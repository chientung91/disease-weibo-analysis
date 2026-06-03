# -*- coding: utf-8 -*-
"""多病原微博专项：病种归类（搜索词 + 正文，互斥优先序）。"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

_ROOT = Path(__file__).resolve().parents[1]
_AP = _ROOT / "analysis_opinion"
if str(_AP) not in sys.path:
    sys.path.insert(0, str(_AP))
import fig1_three_disease_timeline as f1

DISEASES: Tuple[str, ...] = (
    "新冠",
    "流感",
    "基孔肯雅热",
    "登革热",
    "禽流感",
    "猴痘",
    "发热伴血小板减少综合征",
)

# 图例用简称
LEGEND_LABELS: Dict[str, str] = {
    "基孔肯雅热": "基孔肯雅热（基孔）",
    "发热伴血小板减少综合征": "发热伴血小板减少综合征（发热伴）",
}

COLORS: Dict[str, str] = {
    "新冠": "#e74c3c",
    "流感": "#3498db",
    "基孔肯雅热": "#9b59b6",
    "登革热": "#e67e22",
    "禽流感": "#16a085",
    "猴痘": "#f39c12",
    "发热伴血小板减少综合征": "#34495e",
}

_SEARCH_KW_TO_DISEASE: Dict[str, str] = {
    "新冠": "新冠",
    "流感": "流感",
    "基孔肯雅热": "基孔肯雅热",
    "基孔": "基孔肯雅热",
    "登革热": "登革热",
    "禽流感": "禽流感",
    "猴痘": "猴痘",
    "发热伴血小板减少综合征": "发热伴血小板减少综合征",
    "发热伴": "发热伴血小板减少综合征",
}

# (病种, 正文子串)；先匹配者优先（禽流感先于流感等）
_TEXT_RULES: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    (
        "发热伴血小板减少综合征",
        (
            "发热伴血小板减少综合征",
            "发热伴血小板减少",
            "发热伴血小板",
            "血小板减少综合征",
            "新型布尼亚病毒",
            "布尼亚病毒",
            "SFTS",
        ),
    ),
    ("基孔肯雅热", ("基孔肯雅热", "基孔肯雅", "基孔")),
    ("登革热", ("登革热", "登革病毒")),
    ("禽流感", ("禽流感", "H5N1", "H7N9", "H5N6", "H10N3", "高致病性禽流感", "禽流感病毒")),
    ("猴痘", ("猴痘", "mpox", "Mpox", "MPox")),
    (
        "新冠",
        (
            "新冠",
            "新冠病毒",
            "新型冠状病毒",
            "新型冠状病毒肺炎",
            "COVID-19",
            "COVID19",
            "Covid-19",
            "covid-19",
        ),
    ),
    ("流感", ("流感", "流行性感冒", "甲型流感", "乙型流感", "甲流", "乙流")),
)


def strip_html(text: str) -> str:
    return f1.strip_html(text)


def classify_multi_disease(row: Dict[str, Any]) -> Optional[str]:
    """单帖归为一种病；多词命中时按 _TEXT_RULES 顺序取首个。"""
    sk = str(row.get("source_keyword") or "").strip()
    if sk in _SEARCH_KW_TO_DISEASE:
        mapped = _SEARCH_KW_TO_DISEASE[sk]
    else:
        mapped = None

    text = strip_html(str(row.get("content") or ""))
    if not text and mapped:
        return mapped
    if not text:
        return None

    for disease, phrases in _TEXT_RULES:
        if any(p in text for p in phrases):
            return disease

    if mapped:
        return mapped
    return None
