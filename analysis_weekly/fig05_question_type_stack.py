#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""图5：问句帖子的关切类型百分比堆积（关键词互斥分类）。"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import opinion_weekly_common as wc

Q_LABELS = [c[0] for c in wc.QUESTION_CATS]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-glob", action="append", default=[])
    ap.add_argument("--start", default="2026-04-01")
    ap.add_argument("--end", default="2026-05-31")
    ap.add_argument("-o", "--output", type=Path, default=Path("analysis_weekly/output/figure05_question_type_stack.png"))
    args = ap.parse_args()
    globs = args.data_glob or ["crawl4weibo/data_raw/**/*.jsonl", "MediaCrawler/data/weibo/jsonl/*.jsonl"]
    df = wc.load_posts(globs, args.start, args.end)
    qdf = df[df["qcat"].notna()]
    if qdf.empty:
        raise SystemExit("未识别到问句帖，可调关键词规则")

    mat = []
    for d in wc.DISEASES:
        sub = qdf[qdf["disease"] == d]
        n = len(sub)
        if n == 0:
            mat.append([0.0] * len(Q_LABELS))
            continue
        cts = sub["qcat"].value_counts()
        row = [float(cts.get(lab, 0)) for lab in Q_LABELS]
        s = sum(row)
        mat.append([100.0 * x / s for x in row] if s else [0.0] * len(Q_LABELS))
    mat = np.array(mat).T

    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    colors = plt.cm.Set3(np.linspace(0, 1, len(Q_LABELS)))
    fig, ax = plt.subplots(figsize=(8, 5))
    x = np.arange(len(wc.DISEASES))
    bottom = np.zeros(len(wc.DISEASES))
    for i, lab in enumerate(Q_LABELS):
        ax.bar(x, mat[i], bottom=bottom, label=lab, color=colors[i], width=0.55, edgecolor="white", linewidth=0.4)
        bottom += mat[i]
    ax.set_xticks(x)
    ax.set_xticklabels(list(wc.DISEASES))
    ax.set_ylabel("占比（%，仅问句帖）")
    ax.set_ylim(0, 100)
    ax.set_title("图5  公众关切问题类型分布（问句内分面）")
    ax.legend(loc="center left", bbox_to_anchor=(1.02, 0.5), fontsize=8)
    fig.tight_layout()
    out = args.output.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"已保存: {out}")


if __name__ == "__main__":
    main()
