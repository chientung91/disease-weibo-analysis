#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""图11：负面帖四类情绪占比堆积（关键词）。"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import opinion_weekly_common as wc


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-glob", action="append", default=[])
    ap.add_argument("--start", default="2026-04-01")
    ap.add_argument("--end", default="2026-05-31")
    ap.add_argument("-o", "--output", type=Path, default=Path("analysis_weekly/output/figure11_emotion_type_stack.png"))
    args = ap.parse_args()
    globs = args.data_glob or ["crawl4weibo/data_raw/**/*.jsonl", "MediaCrawler/data/weibo/jsonl/*.jsonl"]
    df = wc.load_posts(globs, args.start, args.end)
    neg = df[df["is_neg"]].copy()
    if neg.empty:
        raise SystemExit("无负面帖")
    neg["emo"] = neg["content"].map(wc.classify_emotion)

    mat = []
    for d in wc.DISEASES:
        sub = neg[neg["disease"] == d]
        n = len(sub)
        if n == 0:
            mat.append([0.0] * len(wc.EMO_TYPES))
            continue
        cts = sub["emo"].value_counts()
        row = [float(cts.get(e, 0)) for e in wc.EMO_TYPES]
        s = sum(row)
        mat.append([100.0 * x / s for x in row] if s else [0.0] * len(wc.EMO_TYPES))
    mat = np.array(mat).T

    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    fig, ax = plt.subplots(figsize=(7, 5))
    x = np.arange(len(wc.DISEASES))
    bottom = np.zeros(len(wc.DISEASES))
    colors = ["#8e44ad", "#c0392b", "#f39c12", "#2980b9"]
    for i, lab in enumerate(wc.EMO_TYPES):
        ax.bar(x, mat[i], bottom=bottom, label=lab, color=colors[i], width=0.55, edgecolor="white", linewidth=0.4)
        bottom += mat[i]
    ax.set_xticks(x)
    ax.set_xticklabels(list(wc.DISEASES))
    ax.set_ylabel("占比（%，负面帖）")
    ax.set_ylim(0, 100)
    ax.set_title("图11  情绪类型分布（SnowNLP≤0.4 为负面 + 关键词细分）")
    ax.legend(loc="center left", bbox_to_anchor=(1.02, 0.5), fontsize=9)
    fig.tight_layout()
    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"已保存: {out}")


if __name__ == "__main__":
    main()
