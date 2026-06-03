crawl4weibo — 微博/小红书专项爬取与爬后筛选
================================================

〇、与 Git / MediaCrawler 的关系
-----------
- 本目录**会**纳入 GitHub 仓库；**MediaCrawler/** 整目录**不会**（见根目录 .gitignore）。
- 本地仍需在项目根下保留 `MediaCrawler/` 才能执行下文命令；换机安装见 **MEDIACRAWLER_SETUP.txt** 与根目录 **README.md**。
- 配置片段：`weibo_config_values_*.txt`；源码补丁清单：**MEDIACRAWLER_SETUP.txt**。

一、目标（早期 flu_hanta 专项）
-----------
- 时间：发帖时间 2025-11-01 ～ 2026-05-01（上海时区日界）。
- 关键词：甲流、乙流、汉坦（可再扩展同义词多跑几轮）。
- 地域：仅关心 **北京、上海、广东**（以微博 **IP 属地** `region_name` 为准；与「打卡定位」不同）。
- 数据目录：建议单独 `--save_data_path`，避免与历史 `data/weibo` 混在一起。

二、MediaCrawler 已增加的能力（子模块内）
-----------
1. 命令行 `--max-notes`：控制搜索模式最大帖量（原仅能在 base_config 改）。
2. `config/weibo_config.py` 末尾四项（默认关闭）：
   - `WEIBO_SEARCH_CONTAINER_SUFFIX`：尝试在搜索 `containerid` 后追加时间参数（**是否生效以微博接口为准**；不生效时仍依赖爬后筛选）。
   - `WEIBO_SAVE_ONLY_IP_SUBSTRINGS`：非空时 **落盘前** 仅保留 IP 属地包含指定子串的帖。
   - `WEIBO_SAVE_TIME_START_TS` / `WEIBO_SAVE_TIME_END_TS`：Unix 秒，落盘前时间窗（与上项可同时开）。

专项建议填写（复制到 `MediaCrawler/config/weibo_config.py` 对应变量上，**替换**默认空值）：

   WEIBO_SEARCH_CONTAINER_SUFFIX = ""
   WEIBO_SAVE_ONLY_IP_SUBSTRINGS = ("北京", "上海", "广东")
   WEIBO_SAVE_TIME_START_TS = 1761926400
   WEIBO_SAVE_TIME_END_TS = 1777651199

**不要**再把 `timescope=custom:...` 拼进 `containerid`：在移动端搜索里极易导致第 1 页就无结果或第 2 页起 `ok=0`「这里还没有内容」。时间窗请只用上面两个时间戳 + 爬后 `filter_weibo_jsonl.py`。

（时间戳对应 2025-11-01 00:00 与 2026-05-01 23:59:59 上海时区。）

若你曾粘贴过带 `timescope` 的旧版，请改回 `WEIBO_SEARCH_CONTAINER_SUFFIX = ""` 后重爬。

爬完后若需恢复默认，把上述改回：

   WEIBO_SEARCH_CONTAINER_SUFFIX = ""
   WEIBO_SAVE_ONLY_IP_SUBSTRINGS = ()
   WEIBO_SAVE_TIME_START_TS = None
   WEIBO_SAVE_TIME_END_TS = None

三、执行爬取（在 MediaCrawler 目录）
-----------
示例：单独目录 + 大条数 + 关评论（加快翻页）。

   cd MediaCrawler
   uv sync
   uv run main.py --platform wb --lt qrcode --type search \
     --keywords "甲流,乙流,汉坦" \
     --save_data_path "../crawl4weibo/data_raw/flu_hanta_weibo" \
     --get_comment false \
     --max-notes 4000

说明：
- 若接口仍大量返回时间窗外帖子，**以落盘筛选与爬后脚本为准**。
- 可多跑几轮：改 `WEIBO_SEARCH_TYPE` 为 `real_time` / `popular` 与 `default` 交替，或扩展关键词（如「甲型流感」「乙型流感」「HFRS」「流行性出血热」）再跑，**换不同 `--save_data_path` 子目录** 以免混写。

四、爬后筛选（不依赖落盘过滤时也可用）
-----------

   cd ..   # 回到项目根 2025ZD01900804
   python crawl4weibo/filter_weibo_jsonl.py \
     --glob "crawl4weibo/data_raw/flu_hanta_weibo/weibo/jsonl/search_contents*.jsonl" \
     --out-dir crawl4weibo/data_filtered/flu_hanta_weibo \
     --start 2025-11-01 --end 2026-05-01 \
     --regions "北京,上海,广东"

五、一键脚本（可选）
-----------
   bash crawl4weibo/run_flu_hanta_crawl.sh

脚本内会提示先改好 `weibo_config.py` 四项再开始。

5.0 新批次（2026-05-19）：北上广 + 2026-01-01 起 + 微博与小红书
-----------
   落盘：crawl4weibo/data_raw/flu_hanta_bjshgd_20260519/
   筛选：crawl4weibo/data_filtered/flu_hanta_bjshgd_20260519/

   bash crawl4weibo/run_bjshgd_crawl_20260519.sh

   已写入 weibo_config / xhs_config 落盘过滤；小红书逻辑见 store/xhs/__init__.py。
   爬后双保险：python crawl4weibo/filter_platform_jsonl.py（支持微博与小红书字段）。

5.2 多病原全国微博（2026-05-19）：2026-01-01 起，不限地域，保留 ip_location
-----------
   关键词：新冠、流感、基孔肯雅热/基孔、登革热、禽流感、猴痘、发热伴血小板减少综合征/发热伴
   落盘：crawl4weibo/data_raw/multi_disease_weibo_20260519/
   筛选：crawl4weibo/data_filtered/multi_disease_weibo_20260519/（--all-regions，仅时间）

   bash crawl4weibo/run_multi_disease_weibo_20260519.sh

   weibo_config：WEIBO_SAVE_ONLY_IP_SUBSTRINGS = ()，见 weibo_config_values_multi_disease_20260101.txt

5.1 报错 DataFetchError / Weibo API ok=0（你遇到的这类栈）
-----------
含义：微博 JSON 里 `ok` 为 0，接口拒绝本次请求。请**先看日志里同一行附近的** `[WeiboClient.request] ... res:{...}` 整段 JSON，里面 `msg`、`errno` 才是原因。

常见处理（按优先试）：

1. **先关掉时间后缀**  
   把 `WEIBO_SEARCH_CONTAINER_SUFFIX = ""`（很多情况下 H5 不认 `timescope` 拼在 `containerid` 里会导致 ok=0）。时间仍可用 `WEIBO_SAVE_TIME_*` + 爬后 `filter_weibo_jsonl.py` 保证。

2. **登录态 / Cookie**  
   CDP 断连后若仍报错：重新打开 m.weibo.cn、重新扫码；或暂时 `ENABLE_CDP_MODE = False` 用内置浏览器完整走一遍登录。

3. **风控 / 频率**  
   降低 `--max-notes`、拉长 `CRAWLER_MAX_SLEEP_SEC`，换时段再跑。

4. **已改进**  
   再次报错时，异常文案会带上 `msg` 与 `errno`，便于对照微博侧说明。  
   若 `msg` 为 **「这里还没有内容」** 等无更多结果提示，客户端会当作**空页**处理并结束该关键词翻页（不再 tenacity 重试崩溃）。

六、合规
-----------
学习研究用途，遵守法律法规与微博使用条款，控制频率。

七、相关文档
-----------
   根目录 README.md、INSTRUCTIONS.txt
   crawl4weibo/MEDIACRAWLER_SETUP.txt
   analysis_weekly/README.txt（多病原按周/地图等）
