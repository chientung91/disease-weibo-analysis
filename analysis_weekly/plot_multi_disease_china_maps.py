#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
七种病原微博发帖量：按省投影到中国地图（热力 choropleth）。
默认：去重后、2026-04-25 起近 30 日、filtered_contents.jsonl。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import PatchCollection
from matplotlib.colors import Normalize
from matplotlib.patches import Polygon

_ROOT = Path(__file__).resolve().parents[1]
_AW = Path(__file__).resolve().parent
for p in (_AW, _ROOT / "analysis_opinion"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import fig1_three_disease_timeline as f1
import china_province as cp
import multi_disease_common as md

DEFAULT_JSONL = (
    "crawl4weibo/data_filtered/multi_disease_weibo_20260519/weibo/filtered_contents.jsonl"
)
GEOJSON_PATH = _AW / "assets" / "china_provinces.geojson"


def _rings_from_geometry(geom: Dict[str, Any]) -> List[List[List[float]]]:
    """返回若干外环坐标列表（经纬度）。"""
    gtype = geom.get("type")
    coords = geom.get("coordinates") or []
    rings: List[List[List[float]]] = []
    if gtype == "Polygon":
        if coords:
            rings.append(coords[0])
    elif gtype == "MultiPolygon":
        for poly in coords:
            if poly:
                rings.append(poly[0])
    return rings


def load_geo_features(path: Path) -> List[Tuple[str, List[Polygon]]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    out: List[Tuple[str, List[Polygon]]] = []
    for feat in data.get("features", []):
        geo_name = str(feat.get("properties", {}).get("name") or "").strip()
        if not geo_name:
            continue
        short = cp.geo_name_to_short(geo_name)
        if short is None:
            continue
        polys: List[Polygon] = []
        for ring in _rings_from_geometry(feat.get("geometry") or {}):
            if len(ring) < 3:
                continue
            polys.append(Polygon(ring, closed=True))
        if polys:
            out.append((short, polys))
    return out


def load_posts(
    jsonl: Path,
    start: str,
    end: Optional[str],
) -> pd.DataFrame:
    start_cn = pd.Timestamp(start, tz="Asia/Shanghai").normalize()
    end_cn = (
        pd.Timestamp(end, tz="Asia/Shanghai").normalize()
        if end
        else None
    )
    rows: List[Dict[str, Any]] = []
    for row in f1.iter_jsonl_rows([str(jsonl.resolve())]):
        ts = f1.parse_create_ts(row)
        if ts is None:
            continue
        day = ts.tz_convert("Asia/Shanghai").normalize()
        if day < start_cn:
            continue
        if end_cn is not None and day > end_cn:
            continue
        disease = md.classify_multi_disease(row)
        if disease is None:
            continue
        province = cp.ip_to_province(row.get("ip_location"))
        rows.append(
            {
                "note_id": str(row.get("note_id") or ""),
                "disease": disease,
                "province": province,
            }
        )
    df = pd.DataFrame(rows)
    if not df.empty and df["note_id"].str.len().gt(0).any():
        df = df.drop_duplicates(subset=["note_id"])
    return df


def draw_china_heatmap(
    ax: plt.Axes,
    geo_features: List[Tuple[str, List[Polygon]]],
    counts: Dict[str, int],
    *,
    cmap: str = "YlOrRd",
    vmax: Optional[float] = None,
) -> PatchCollection:
    patches: List[Polygon] = []
    values: List[float] = []
    for prov, polys in geo_features:
        n = float(counts.get(prov, 0))
        for poly in polys:
            patches.append(poly)
            values.append(n)
    arr = np.array(values, dtype=float)
    vmax_use = float(vmax if vmax is not None else (arr.max() if arr.max() > 0 else 1.0))
    norm = Normalize(vmin=0, vmax=vmax_use)
    coll = PatchCollection(
        patches,
        cmap=cmap,
        norm=norm,
        edgecolor="#666666",
        linewidth=0.15,
    )
    coll.set_array(arr)
    ax.add_collection(coll)
    ax.set_xlim(73, 136)
    ax.set_ylim(17, 54)
    ax.set_aspect("equal")
    ax.axis("off")
    return coll


def main() -> None:
    ap = argparse.ArgumentParser(description="七病种的省级中国地图热力图")
    ap.add_argument("--jsonl", type=Path, default=Path(DEFAULT_JSONL))
    ap.add_argument("--start", default="2026-04-25")
    ap.add_argument(
        "--end",
        default=None,
        help="含当日；默认 start+29 天（共 30 个自然日）",
    )
    ap.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path(
            "analysis_weekly/output/multi_disease_china_maps_20260425_30d.png"
        ),
    )
    args = ap.parse_args()

    if not args.jsonl.is_file():
        raise SystemExit(f"数据不存在: {args.jsonl}")
    if not GEOJSON_PATH.is_file():
        raise SystemExit(
            f"缺少省界 GeoJSON: {GEOJSON_PATH}\n"
            "可执行: curl -fsSL -o analysis_weekly/assets/china_provinces.geojson "
            "https://geo.datav.aliyun.com/areas_v3/bound/100000_full.json"
        )

    start_ts = pd.Timestamp(args.start, tz="Asia/Shanghai").normalize()
    if args.end:
        end_ts = pd.Timestamp(args.end, tz="Asia/Shanghai").normalize()
    else:
        end_ts = start_ts + pd.Timedelta(days=29)

    df = load_posts(args.jsonl, args.start, end_ts.strftime("%Y-%m-%d"))
    if df.empty:
        raise SystemExit("时间窗内无帖子。")

    geo_features = load_geo_features(GEOJSON_PATH)
    mapped = df[df["province"].notna()]
    n_total = len(df)
    n_mapped = len(mapped)

    counts = (
        mapped.groupby(["disease", "province"]).size().unstack(fill_value=0).astype(int)
    )
    # 保证七病行齐全
    for d in md.DISEASES:
        if d not in counts.index:
            counts.loc[d] = 0
    counts = counts.reindex(list(md.DISEASES)).fillna(0).astype(int)

    plt.rcParams["font.sans-serif"] = [
        "PingFang SC",
        "Heiti SC",
        "SimHei",
        "Arial Unicode MS",
        "DejaVu Sans",
    ]
    plt.rcParams["axes.unicode_minus"] = False

    fig, axes = plt.subplots(3, 3, figsize=(16, 14))
    axes_flat = axes.flatten()
    period = f"{args.start} ~ {end_ts.strftime('%Y-%m-%d')}"

    for i, disease in enumerate(md.DISEASES):
        ax = axes_flat[i]
        prov_counts = counts.loc[disease].to_dict()
        sub = mapped[mapped["disease"] == disease]
        n_dis = len(df[df["disease"] == disease])
        n_dis_map = len(sub)
        vmax = max(prov_counts.values()) if prov_counts else 1
        coll = draw_china_heatmap(ax, geo_features, prov_counts, vmax=max(vmax, 1))
        cbar = fig.colorbar(coll, ax=ax, fraction=0.035, pad=0.02)
        cbar.set_label("发帖量（条）", fontsize=8)
        label = md.LEGEND_LABELS.get(disease, disease)
        ax.set_title(
            f"{label}\n{period}｜可上图 {n_dis_map}/{n_dis} 条",
            fontsize=10,
        )

    for j in range(len(md.DISEASES), len(axes_flat)):
        axes_flat[j].axis("off")

    fig.suptitle(
        f"微博七种病原发帖量省级分布（去重｜ip_location 属地｜{period}）",
        fontsize=13,
        y=0.98,
    )
    fig.text(
        0.5,
        0.02,
        f"全样本 {n_total} 条；可识别省级属地 {n_mapped} 条（{100 * n_mapped / n_total:.1f}%）；"
        f"无属地/境外未着色",
        ha="center",
        fontsize=9,
        color="#444444",
    )
    fig.subplots_adjust(left=0.02, right=0.98, top=0.92, bottom=0.05, hspace=0.35, wspace=0.15)

    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)

    csv_out = out.with_name("multi_disease_china_province_counts_20260425_30d.csv")
    counts.to_csv(csv_out, encoding="utf-8-sig")

    print(f"时间窗: {period}")
    print(f"去重帖数: {n_total}；可映射省级: {n_mapped}")
    print(f"已保存: {out}")
    print(f"已保存: {csv_out}")


if __name__ == "__main__":
    main()
