#!/usr/bin/env bash
# 多病原微博专项：2026-01-01 起，全国不限地域，保留 ip_location
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MC="$ROOT/MediaCrawler"
RAW="$ROOT/crawl4weibo/data_raw/multi_disease_weibo_20260519"
FILTERED="$ROOT/crawl4weibo/data_filtered/multi_disease_weibo_20260519"
KEYWORDS="新冠,流感,基孔肯雅热,基孔,登革热,禽流感,猴痘,发热伴血小板减少综合征,发热伴"
MAX_NOTES="${MAX_NOTES:-4000}"

mkdir -p "$RAW/weibo/jsonl" "$FILTERED/weibo"

echo "=========================================="
echo "批次: multi_disease_weibo_20260519"
echo "落盘: $RAW"
echo "关键词: $KEYWORDS"
echo "地域: 全国（WEIBO_SAVE_ONLY_IP_SUBSTRINGS 应为空 ()）"
echo "时间: 发帖 >= 2026-01-01"
echo "每条帖含字段 ip_location（发帖地点/发布 IP 属地）"
echo "=========================================="
echo "请确认 MediaCrawler/config/weibo_config.py 已按"
echo "  crawl4weibo/weibo_config_values_multi_disease_20260101.txt 配置"
echo "=========================================="
read -r -p "已确认并准备好微博扫码登录后按回车开始… " _

if ! command -v uv &>/dev/null; then
  echo "未找到 uv，请安装 MediaCrawler 依赖后重试。"
  exit 1
fi

cd "$MC"
uv run main.py --platform wb --lt qrcode --type search \
  --keywords "$KEYWORDS" \
  --save_data_path "$RAW" \
  --get_comment false \
  --max-notes "$MAX_NOTES"

cd "$ROOT"

if compgen -G "$RAW/weibo/jsonl/"*.jsonl >/dev/null 2>&1; then
  echo ""
  echo ">>> 爬后筛选（仅时间，不限地域）"
  python3 crawl4weibo/filter_platform_jsonl.py \
    --glob "$RAW/weibo/jsonl/*.jsonl" \
    --out "$FILTERED/weibo/filtered_contents.jsonl" \
    --start 2026-01-01 \
    --all-regions
else
  echo "未找到微博 jsonl，请检查爬取是否成功。"
  exit 1
fi

echo ""
echo "完成。"
echo "  原始 jsonl: $RAW/weibo/jsonl/"
echo "  筛选后:   $FILTERED/weibo/filtered_contents.jsonl"
echo "分析时可用 ip_location 列查看发帖地点。"
