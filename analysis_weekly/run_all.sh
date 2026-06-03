#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export MPLBACKEND=Agg
export MPLCONFIGDIR="${MPLCONFIGDIR:-$ROOT/.matplotlib_cache}"
mkdir -p "$MPLCONFIGDIR"
GLOB='crawl4weibo/data_raw/**/*.jsonl'
for s in fig01_timeline_weekly fig02_region_posts_and_neg fig03_info_anxiety_by_disease \
  fig04_info_anxiety_neg_weekly fig05_question_type_stack fig06_action_oriented_pct \
  fig07_hanta_anxiety_weekly fig08_neg_attribution_stack fig09_region_anxiety_bars \
  fig10_question_neg_scatter fig11_emotion_type_stack fig12_key_events; do
  echo ">>> $s"
  python3 "analysis_weekly/${s}.py" --data-glob "$GLOB"
done
echo "完成。输出: analysis_weekly/output/"
