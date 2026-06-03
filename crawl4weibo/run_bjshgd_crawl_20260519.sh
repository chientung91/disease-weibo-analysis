#!/usr/bin/env bash
# 北上广 × 甲流/乙流/汉坦 | 2026-01-01 起 | 微博 + 小红书
# 落盘目录（带日期戳）：crawl4weibo/data_raw/flu_hanta_bjshgd_20260519/
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MC="$ROOT/MediaCrawler"
RAW="$ROOT/crawl4weibo/data_raw/flu_hanta_bjshgd_20260519"
FILTERED="$ROOT/crawl4weibo/data_filtered/flu_hanta_bjshgd_20260519"
KEYWORDS="甲流,乙流,汉坦"
MAX_NOTES="${MAX_NOTES:-4000}"

mkdir -p "$RAW" "$FILTERED/weibo" "$FILTERED/xhs"

echo "=========================================="
echo "批次目录: $RAW"
echo "关键词: $KEYWORDS"
echo "地域(IP): 北京、上海、广东（见 weibo_config / xhs_config）"
echo "时间: 发帖 >= 2026-01-01（落盘过滤 + 爬后 filter_platform_jsonl）"
echo "=========================================="
echo "请确认 MediaCrawler 已配置："
echo "  config/weibo_config.py  WEIBO_SAVE_ONLY_IP_SUBSTRINGS / WEIBO_SAVE_TIME_START_TS"
echo "  config/xhs_config.py    XHS_SAVE_ONLY_IP_SUBSTRINGS / XHS_SAVE_TIME_START_TS"
echo "=========================================="
read -r -p "已确认并准备好扫码登录后按回车开始微博爬取… " _

if ! command -v uv &>/dev/null; then
  echo "未找到 uv，请先安装 MediaCrawler 依赖（见 MediaCrawler README）。"
  exit 1
fi

cd "$MC"

echo ""
echo ">>> [1/2] 微博搜索爬取"
uv run main.py --platform wb --lt qrcode --type search \
  --keywords "$KEYWORDS" \
  --save_data_path "$RAW" \
  --get_comment false \
  --max-notes "$MAX_NOTES"

echo ""
read -r -p "微博完成。准备好小红书扫码后按回车继续… " _

echo ""
echo ">>> [2/2] 小红书搜索爬取"
uv run main.py --platform xhs --lt qrcode --type search \
  --keywords "$KEYWORDS" \
  --save_data_path "$RAW" \
  --get_comment false \
  --max-notes "$MAX_NOTES"

cd "$ROOT"

echo ""
echo ">>> 爬后筛选（时间 + 北上广 IP）"
if compgen -G "$RAW/weibo/jsonl/"*.jsonl >/dev/null 2>&1; then
  python3 crawl4weibo/filter_platform_jsonl.py \
    --glob "$RAW/weibo/jsonl/*.jsonl" \
    --out "$FILTERED/weibo/filtered_contents.jsonl" \
    --start 2026-01-01 --regions "北京,上海,广东"
else
  echo "未找到微博 jsonl，跳过微博筛选"
fi

if compgen -G "$RAW/xhs/jsonl/"*.jsonl >/dev/null 2>&1; then
  python3 crawl4weibo/filter_platform_jsonl.py \
    --glob "$RAW/xhs/jsonl/*.jsonl" \
    --out "$FILTERED/xhs/filtered_contents.jsonl" \
    --start 2026-01-01 --regions "北京,上海,广东"
else
  echo "未找到小红书 jsonl，跳过小红书筛选"
fi

echo ""
echo "完成。"
echo "  原始: $RAW"
echo "  筛选: $FILTERED"
echo "分析时可指定: --data-glob \"$RAW/**/*.jsonl\" 或筛选后 \"$FILTERED/**/filtered_contents.jsonl\""
