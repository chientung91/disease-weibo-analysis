疾病舆情分析（图1–11）
========================

Git：本目录代码会上传；`output/` 与爬取 `*.jsonl` **不上传**。数据默认读 `crawl4weibo/data_raw/**/*.jsonl`（本地需先爬取）。

环境准备、MediaCrawler：见根目录 **README.md**、**crawl4weibo/MEDIACRAWLER_SETUP.txt**。

环境：

  pip install -r analysis_opinion/requirements.txt

图1：三种疾病舆情时间线总览

  python analysis_opinion/fig1_three_disease_timeline.py \
    --data-glob "crawl4weibo/data_raw/**/*.jsonl"

默认读取所有匹配的 weibo contents 行（含 source_keyword 与 content），时间窗 2026-04-01～2026-05-31（上海时区日历日，可用 --start/--end 覆盖），输出：

  analysis_opinion/output/figure1_three_disease_timeline.png

情感得分：SnowNLP 中文情感，取值视为「积极度」[0,1]，<=0.4 计为负面帖。负面情绪曲线默认仅对**个人帖**计算（排除微博 verified_type 为政府/媒体等，及昵称/认证说明命中主流机构关键词的账号）；发帖量堆叠仍为全部帖。新爬取数据若使用已更新的 MediaCrawler 存盘逻辑，jsonl 会含 user_verified、verified_type、verified_reason 字段，机构判定更准确。可用 --neg-include-official 对比「含机构帖」曲线；--official-verified-types 调整机构 type 列表。

图2：三地舆情热度分布

  python analysis_opinion/fig2_three_region_heat_bars.py \
    --data-glob "crawl4weibo/data_raw/**/*.jsonl"

横轴为北京、上海、广东（按 ip_location 归类；含广东省内常见城市名），纵轴为累积发帖量，分组柱为甲流 / 乙流 / 汉坦。默认时间窗与图1一致（2026-04-01～2026-05-31）。输出：

  analysis_opinion/output/figure2_three_region_heat_bars.png
  analysis_opinion/output/figure2_region_disease_counts.csv

官方账号名单（图3–图11 共用，请按研究扩充）
------------------------------------------
  analysis_opinion/data/official_media_accounts.txt

  每行：纯数字 = user_id；其它文本 = 昵称子串。默认另叠加图1中的接口认证(2,3)与机构昵称关键词（可用 --official-list-only 仅用名单）。

一键出图（图3–图11）
--------------------
  bash analysis_opinion/run_figures_3_11.sh

图3：官方媒体与普通用户发帖量对比
  python analysis_opinion/fig3_official_vs_user_posts.py --data-glob "crawl4weibo/data_raw/**/*.jsonl"
  输出：figure3_official_vs_user_posts.png, figure3_official_user_counts.csv

图4：官方日均发帖量 + 首次响应时间（散点右轴）
  python analysis_opinion/fig4_official_daily_response.py --data-glob "..."
  「首次响应」= 当前样本内该病官方首帖日 − 任意用户首帖日（天）。输出：figure4_official_daily_response.png

图5：官方信息类型百分比堆积（科普/政策/数据通报/情感支持，关键词规则）
  python analysis_opinion/fig5_official_info_type_stack.py --data-glob "..."
  输出：figure5_official_info_type_stack.png

图6：官方发帖量与个人负面情绪滞后相关热力图（皮尔逊 r，蓝负红正）
  python analysis_opinion/fig6_official_neg_lag_heatmap.py --data-glob "..."
  输出：figure6_official_neg_lag_heatmap.png

图7：四类官方信息对次日情绪变化（分组柱，按三病）
  python analysis_opinion/fig7_info_type_neg_effect.py --data-glob "..."
  输出：figure7_info_type_neg_effect.png

图8：三地官方策略雷达（北京/上海/广东；四维度为代理指标，无评论数据）
  python analysis_opinion/fig8_region_radar.py --data-glob "..."
  输出：figure8_region_radar.png

图9：三病分面，官方四类日占比堆叠 + 个人负面情绪折线（默认 2025-11-01～2026-05-01）
  python analysis_opinion/fig9_official_phase_strategy.py --data-glob "..."
  输出：figure9_official_phase_strategy.png

图10：有效/无效官方时段负面帖归因堆积（关键词归因；非 LLM）
  python analysis_opinion/fig10_attribution_effective_invalid.py --data-glob "..."
  输出：figure10_attribution_effective_invalid.png；若样本内无有效/无效日会报错退出。

图11：三病负面个人帖四类情绪占比（恐惧/焦虑/愤怒/悲伤，关键词规则）
  python analysis_opinion/fig11_negative_emotion_stack.py --data-glob "..."
  输出：figure11_negative_emotion_stack.png

说明：图5/7/9/10/11 的信息类型、情绪、归因均为**可编辑的关键词规则**（见 opinion_viz_common.py），与「大模型思维链」不等价；接入 LLM 时需自行替换分类函数并保留接口。图8 雷达为启发式代理。图10 有效/无效窗口规则已按说明实现简化版。

多病原七病种图表见 `analysis_weekly/README.txt`（按周折线、省级热力图等）。
