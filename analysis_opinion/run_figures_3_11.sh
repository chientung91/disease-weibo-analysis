#!/usr/bin/env bash
# 在项目根目录执行：bash analysis_opinion/run_figures_3_11.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
GLOB='crawl4weibo/data_raw/**/*.jsonl'
for s in \
  fig3_official_vs_user_posts \
  fig4_official_daily_response \
  fig5_official_info_type_stack \
  fig6_official_neg_lag_heatmap \
  fig7_info_type_neg_effect \
  fig8_region_radar \
  fig9_official_phase_strategy \
  fig10_attribution_effective_invalid \
  fig11_negative_emotion_stack
do
  echo ">>> $s"
  python3 "analysis_opinion/${s}.py" --data-glob "$GLOB"
done
echo "全部完成。输出目录: analysis_opinion/output/"
