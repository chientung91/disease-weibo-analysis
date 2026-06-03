analysis_weekly（按周/按日/多病原分析）
=====================================

与 `analysis_opinion` 并列。默认**按自然周（周一为周起始，上海时区）**聚合。

Git：本目录代码会上传；`output/`、`*.jsonl` 数据**不上传**（根目录 .gitignore）。需先有本地爬取数据或指定 `--jsonl` / `--data-glob`。

环境准备、MediaCrawler 安装：见根目录 **README.md**。

环境：

  pip install -r analysis_weekly/requirements.txt

一键出图（图1–图12）：

  bash analysis_weekly/run_all.sh

无界面或缓存目录不可写时，可先执行：

  export MPLBACKEND=Agg
  export MPLCONFIGDIR="$PWD/.matplotlib_cache"
  mkdir -p "$MPLCONFIGDIR"

单图示例：

  python3 analysis_weekly/fig01_timeline_weekly.py --data-glob "crawl4weibo/data_raw/**/*.jsonl"

关键事件（图12）：

  编辑 `analysis_weekly/data/key_events.txt`，每行 `YYYY-MM-DD|说明`（# 开头为注释）。

说明
----
- **负面帖占比（图1 右轴及图2/4/10/12 同类曲线）**：SnowNLP 积极度 ≤0.4 计为负面；**每周每病**「负面帖数 / 当周该病帖数 ×100」，为 **0–100 的绝对百分比**，**不在周与周之间做 min-max**，避免「相对排序」误解。
- **信息缺失焦虑 / 问句类型 / 行动词 / 归因 / 情绪细分**：当前为 **关键词与规则**（见 `opinion_weekly_common.py`）；「大模型复核 / 思维链」需自行替换或离线打标后读入。
- **图2 下图**：各地区×各病在研究期内「各周负面帖占比」的**算术平均（%）**。
- **图10**：横轴为某问题类在**该周全部帖**中的占比（%），纵轴为该病该周**负面帖占比（%）**（与图1 右轴一致）。

**周帖审核导出**（`audit_fig01_week_posts.py`）：

  python3 analysis_weekly/audit_fig01_week_posts.py --list-weeks
  python3 analysis_weekly/audit_fig01_week_posts.py --disease 甲流 --last-week
  python3 analysis_weekly/audit_fig01_week_posts.py --disease 甲流 --all-weeks

输出目录：`analysis_weekly/output/`（figure01_*.png … figure12_*.png）。

多病原专项（七病种，依赖 filtered jsonl）
----------------------------------------
数据示例：

  crawl4weibo/data_filtered/multi_disease_weibo_20260519/weibo/filtered_contents.jsonl

脚本：

  python3 analysis_weekly/plot_weibo_weekly_posts_multi_disease.py --start 2026-04-01
  python3 analysis_weekly/plot_multi_disease_china_maps.py --start 2026-04-25

病种规则：`multi_disease_common.py`；省级地图：`china_province.py`，省界 `assets/china_provinces.geojson`。

北上广三病按周/按日（甲流/乙流/汉坦）
----------------------------------------

  python3 analysis_weekly/plot_weibo_weekly_posts_bjshgd.py --start 2026-01-01
  python3 analysis_weekly/plot_weibo_daily_posts_bjshgd.py --start 2026-04-18

相关文档：根目录 README.md、crawl4weibo/README.txt。
