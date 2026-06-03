# -*- coding: utf-8 -*-
"""微博 ip_location → 省级简称（用于中国地图）。"""

from __future__ import annotations

import re
from typing import Dict, Optional, Tuple

# GeoJSON（阿里 DataV）名称 → 与微博 ip 属地一致的简称
GEO_NAME_TO_SHORT: Dict[str, str] = {
    "北京市": "北京",
    "天津市": "天津",
    "河北省": "河北",
    "山西省": "山西",
    "内蒙古自治区": "内蒙古",
    "辽宁省": "辽宁",
    "吉林省": "吉林",
    "黑龙江省": "黑龙江",
    "上海市": "上海",
    "江苏省": "江苏",
    "浙江省": "浙江",
    "安徽省": "安徽",
    "福建省": "福建",
    "江西省": "江西",
    "山东省": "山东",
    "河南省": "河南",
    "湖北省": "湖北",
    "湖南省": "湖南",
    "广东省": "广东",
    "广西壮族自治区": "广西",
    "海南省": "海南",
    "重庆市": "重庆",
    "四川省": "四川",
    "贵州省": "贵州",
    "云南省": "云南",
    "西藏自治区": "西藏",
    "陕西省": "陕西",
    "甘肃省": "甘肃",
    "青海省": "青海",
    "宁夏回族自治区": "宁夏",
    "新疆维吾尔自治区": "新疆",
    "台湾省": "台湾",
    "香港特别行政区": "香港",
    "澳门特别行政区": "澳门",
}

CHINA_PROVINCES: Tuple[str, ...] = tuple(GEO_NAME_TO_SHORT.values())

# 常见地级市 → 省（微博有时只显示市名）
CITY_TO_PROVINCE: Dict[str, str] = {
    "广州": "广东",
    "深圳": "广东",
    "珠海": "广东",
    "佛山": "广东",
    "东莞": "广东",
    "中山": "广东",
    "惠州": "广东",
    "汕头": "广东",
    "湛江": "广东",
    "茂名": "广东",
    "肇庆": "广东",
    "江门": "广东",
    "韶关": "广东",
    "清远": "广东",
    "梅州": "广东",
    "河源": "广东",
    "阳江": "广东",
    "潮州": "广东",
    "揭阳": "广东",
    "汕尾": "广东",
    "云浮": "广东",
    "杭州": "浙江",
    "宁波": "浙江",
    "温州": "浙江",
    "嘉兴": "浙江",
    "湖州": "浙江",
    "绍兴": "浙江",
    "金华": "浙江",
    "衢州": "浙江",
    "舟山": "浙江",
    "台州": "浙江",
    "丽水": "浙江",
    "南京": "江苏",
    "苏州": "江苏",
    "无锡": "江苏",
    "常州": "江苏",
    "南通": "江苏",
    "扬州": "江苏",
    "徐州": "江苏",
    "盐城": "江苏",
    "泰州": "江苏",
    "镇江": "江苏",
    "连云港": "江苏",
    "淮安": "江苏",
    "宿迁": "江苏",
    "成都": "四川",
    "武汉": "湖北",
    "西安": "陕西",
    "郑州": "河南",
    "济南": "山东",
    "青岛": "山东",
    "长沙": "湖南",
    "福州": "福建",
    "厦门": "福建",
    "昆明": "云南",
    "贵阳": "贵州",
    "南昌": "江西",
    "合肥": "安徽",
    "石家庄": "河北",
    "太原": "山西",
    "沈阳": "辽宁",
    "大连": "辽宁",
    "长春": "吉林",
    "哈尔滨": "黑龙江",
    "南宁": "广西",
    "海口": "海南",
    "三亚": "海南",
    "兰州": "甘肃",
    "银川": "宁夏",
    "西宁": "青海",
    "乌鲁木齐": "新疆",
    "拉萨": "西藏",
    "呼和浩特": "内蒙古",
}

# 明显境外 / 非省级，不参与中国省图
_OVERSEAS_HINTS: Tuple[str, ...] = (
    "美国",
    "日本",
    "英国",
    "法国",
    "德国",
    "加拿大",
    "澳大利亚",
    "新加坡",
    "韩国",
    "泰国",
    "越南",
    "印度",
    "俄罗斯",
    "埃塞俄比亚",
    "海外",
    "境外",
    "欧洲",
    "非洲",
)

_IP_ALIASES: Tuple[Tuple[str, str], ...] = (
    ("中国香港", "香港"),
    ("中国澳门", "澳门"),
    ("中国台湾", "台湾"),
    ("香港", "香港"),
    ("澳门", "澳门"),
    ("台湾", "台湾"),
)


def geo_name_to_short(geo_name: str) -> Optional[str]:
    return GEO_NAME_TO_SHORT.get(geo_name.strip())


def short_to_geo_name(short: str) -> Optional[str]:
    for g, s in GEO_NAME_TO_SHORT.items():
        if s == short:
            return g
    return None


def ip_to_province(ip_raw: object) -> Optional[str]:
    """
    将微博 ip_location 归到省级简称；境外或无法识别返回 None。
    """
    ip = str(ip_raw or "").strip()
    ip = re.sub(r"^发布于\s*", "", ip)
    if not ip:
        return None
    if any(h in ip for h in _OVERSEAS_HINTS):
        return None
    for alias, prov in _IP_ALIASES:
        if alias in ip or ip == alias:
            return prov
    # 直辖市/省名直接匹配（长名优先）
    for prov in sorted(CHINA_PROVINCES, key=len, reverse=True):
        if ip == prov or ip.startswith(prov):
            return prov
    for city, prov in sorted(CITY_TO_PROVINCE.items(), key=lambda x: -len(x[0])):
        if ip == city or ip.startswith(city):
            return prov
    return None
