# 疾病舆情：微博爬取脚本与分析代码

学习研究用途。爬取请遵守各平台服务条款，合理控制频率。

本仓库**仅包含**自研脚本与分析代码；**不包含** [MediaCrawler](https://github.com/NanmiCoder/MediaCrawler) 源码、爬取 jsonl 数据及图表输出。

## 目录结构

| 路径 | 是否纳入 Git | 说明 |
|------|----------------|------|
| `crawl4weibo/` | 是 | 爬取脚本、爬后筛选、配置片段、`MEDIACRAWLER_SETUP.txt` |
| `analysis_opinion/` | 是（无 `output/`） | 舆情图 1–11 |
| `analysis_weekly/` | 是（无 `output/`） | 按周/按日/多病原/省级地图等 |
| `MediaCrawler/` | **否** | 本地 clone 的官方爬虫 + 课题补丁 |
| `INSTRUCTIONS.txt` | 是 | 课题总说明（含 Git 策略） |

## 不上传的内容（`.gitignore`）

- `MediaCrawler/` 整个目录  
- `crawl4weibo/data_raw/`、`crawl4weibo/data_filtered/`  
- `analysis_opinion/output/`、`analysis_weekly/output/`  
- 所有 `*.jsonl`（爬取样本）  
- `.env`、`browser_data/`、Python 缓存等  

## 首次环境准备

### 1. 克隆本仓库

```bash
git clone git@github.com:<你的用户名>/<仓库名>.git
cd <仓库名>
```

### 2. 安装 MediaCrawler

```bash
git clone https://github.com/NanmiCoder/MediaCrawler.git
cd MediaCrawler && uv sync
```

### 3. 应用配置与源码补丁

1. 按专项将 [`crawl4weibo/weibo_config_values_*.txt`](crawl4weibo/) 写入 `MediaCrawler/config/weibo_config.py`  
2. 北上广 + 小红书批次还需改 `config/xhs_config.py`  
3. **务必**对照 [`crawl4weibo/MEDIACRAWLER_SETUP.txt`](crawl4weibo/MEDIACRAWLER_SETUP.txt) 同步 `store/weibo`、`store/xhs`、`cmd_arg/arg.py` 等补丁（仅改 config 时 `--max-notes` 与落盘过滤可能无效）

| 配置片段文件 | 用途 |
|--------------|------|
| `weibo_config_values_ready_to_paste.txt` | 2025-11～2026-05，北上广 IP |
| `weibo_config_values_20260101_bjshgd.txt` | 2026-01-01 起，北上广 |
| `weibo_config_values_multi_disease_20260101.txt` | 2026-01-01 起，全国 |

### 4. 安装分析依赖

```bash
pip install -r analysis_weekly/requirements.txt
pip install -r analysis_opinion/requirements.txt
# 可选: pip install -r requirements-analysis.txt
```

## 常用命令

### 爬取（项目根执行；脚本会 `cd MediaCrawler`）

```bash
bash crawl4weibo/run_multi_disease_weibo_20260519.sh   # 七病种全国微博
bash crawl4weibo/run_bjshgd_crawl_20260519.sh          # 北上广 甲流/乙流/汉坦 + 小红书
bash crawl4weibo/run_flu_hanta_crawl.sh                # 早期 flu_hanta 专项
```

数据落在 `crawl4weibo/data_raw/`、`data_filtered/`（本地 only）。

### 分析

```bash
# 七病种按周发帖量
python3 analysis_weekly/plot_weibo_weekly_posts_multi_disease.py \
  --jsonl crawl4weibo/data_filtered/multi_disease_weibo_20260519/weibo/filtered_contents.jsonl \
  --start 2026-04-01

# 七病种省级热力图（近 30 日）
python3 analysis_weekly/plot_multi_disease_china_maps.py --start 2026-04-25

# 甲流/乙流/汉坦 图 1–11
bash analysis_opinion/run_figures_3_11.sh
python3 analysis_opinion/fig1_three_disease_timeline.py --data-glob "crawl4weibo/data_raw/**/*.jsonl"
```

省界数据：`analysis_weekly/assets/china_provinces.geojson`（已纳入仓库）。

## 推送到 GitHub（公开或私有）

公开库将 `--private` 改为 `--public`（或省略 visibility 参数时 gh 可能交互询问）。

```bash
git init
git add .
git status   # 确认无 MediaCrawler/、data_raw/、output/、*.jsonl
git commit -m "Initial commit: crawl and analysis scripts"

# 公开库
gh repo create <仓库名> --public --source=. --remote=origin --push

# 若仍要私有库，把 --public 换成 --private
```

网页建库时在 https://github.com/new 选择 **Public** 或 **Private** 即可。

## 文档索引

| 文档 | 内容 |
|------|------|
| [INSTRUCTIONS.txt](INSTRUCTIONS.txt) | 课题总说明、Git 与 MediaCrawler、早期分析脚本 |
| [crawl4weibo/README.txt](crawl4weibo/README.txt) | 爬取参数、批次脚本、报错处理 |
| [crawl4weibo/MEDIACRAWLER_SETUP.txt](crawl4weibo/MEDIACRAWLER_SETUP.txt) | MediaCrawler 安装与补丁清单 |
| [analysis_weekly/README.txt](analysis_weekly/README.txt) | 按周图 1–12、多病原脚本 |
| [analysis_opinion/README.txt](analysis_opinion/README.txt) | 图 1–11 用法 |

## 说明

- **不上传 MediaCrawler** 不影响本机已配置好的环境；新机器需按上文「首次环境准备」操作。  
- 建议在原开发机保留一份已打补丁的 `MediaCrawler/` 压缩包，便于换机覆盖。
