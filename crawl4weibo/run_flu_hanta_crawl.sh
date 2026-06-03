#!/usr/bin/env bash
# 甲流/乙流/汉坦 微博专项爬取示例（不修改项目根分析脚本）
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MC="$ROOT/MediaCrawler"
RAW="$ROOT/crawl4weibo/data_raw/flu_hanta_weibo"

echo "=========================================="
echo "请先编辑: $MC/config/weibo_config.py"
echo "  设置 WEIBO_SAVE_ONLY_IP_SUBSTRINGS / 时间戳 / 可选 WEIBO_SEARCH_CONTAINER_SUFFIX"
echo "详见: $ROOT/crawl4weibo/README.txt"
echo "=========================================="
read -r -p "已确认后按回车继续… " _

mkdir -p "$RAW"
cd "$MC"
if ! command -v uv &>/dev/null; then
  echo "未找到 uv，请按 MediaCrawler README 安装后重试。"
  exit 1
fi

uv run main.py --platform wb --lt qrcode --type search \
  --keywords "甲流,乙流,汉坦" \
  --save_data_path "$RAW" \
  --get_comment false \
  --max-notes 4000

echo "完成。原始 jsonl 位于: $RAW/weibo/jsonl/"
echo "可选爬后筛选:"
echo "  python $ROOT/crawl4weibo/filter_weibo_jsonl.py --glob \"$RAW/weibo/jsonl/search_contents*.jsonl\" --out-dir $ROOT/crawl4weibo/data_filtered/flu_hanta_weibo --start 2025-11-01 --end 2026-05-01"
