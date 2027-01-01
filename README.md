# 📈 Stock Skills for Codex

[![Skills](https://img.shields.io/badge/Codex-8%20Skills-2563eb)](#skills)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/License-MIT-16803c)](LICENSE)

在 Codex 里用中文查 A 股行情、分析走势、筛选股票、跟踪自选股，再把当时的判断留到 30 天后复盘。

> **试着问 Codex**  
> “贵州茅台最近一次收盘是多少？看一下近 120 根日线，告诉我它是否站上 20 日均线。请列出数据来源、交易日和计算依据。”

行情来自腾讯财经和新浪财经，无需行情 API Key。Python 在本地计算指标、筛选股票和生成 Markdown 报告。自选股配置和研究日志保存在本地，不接入券商账户，不自动下单。

[快速安装](#install) · [8 个技能](#skills) · [实战示例](#examples) · [数据说明](#data) · [常见问题](#faq)

<a id="install"></a>

## 🚀 快速安装

### 方式一 · 让 Codex 安装

复制下面这段话发给 Codex 即可。

```text
请从 https://github.com/ByteZenith-cpu/Stock-Skills-for-codex 安装 8 个 A 股研究 Skills。
将仓库克隆到长期保留的目录，检查脚本后创建独立 Python 虚拟环境，
安装 requirements.txt，再用该环境运行 install.py。跳过已有的同名技能。
最后查询 600519，核对行情来源、数据日期和收盘价，告诉我安装和跳过了哪些技能。
```

### 方式二 · 自己安装

建议使用 Python 3.12 和 Git。先选择一个长期保留项目的目录。

```bash
git clone https://github.com/ByteZenith-cpu/Stock-Skills-for-codex.git
cd Stock-Skills-for-codex
```

**Windows · PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe install.py
.\.venv\Scripts\python.exe -X utf8 astock_data_source.py get-realtime --code 600519
```

**macOS / Linux**

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python install.py
.venv/bin/python astock_data_source.py get-realtime --code 600519
```

安装后重启 Codex，新开对话输入 `$astock-data-source 查询 600519，注明日期和来源`。

> [!IMPORTANT]
> 安装器会在 `~/.codex/skills/<技能名>/` 生成 `SKILL.md`，其中记录了脚本和 Python 解释器的绝对路径。请保留仓库与虚拟环境。已有同名目录会跳过，旧版本不会自动更新。

<a id="skills"></a>

## 🧰 8 个技能，按任务选择

点击技能名可以查看对应源码。对话中使用 `$技能名` 可明确指定要用的工具。

| 想做什么 | Skill | 可以这样问 |
|---|---|---|
| 查行情和历史日线 | [astock-data-source](astock_data_source.py) | 看一下 601991 最近 60 根日线，列出最后 5 天的量价 |
| 分析个股 | [stock-technical-analysis](stock_technical_analysis.py) | 600519 的 MACD 刚刚金叉，还是已经在零轴上方运行了一段时间？ |
| 条件选股 | [screener](screener.py) | 找出 PE 在 0 到 20 之间、PB 低于 2 且站上 MA20 的股票 |
| 监控自选股 | [watchlist-monitor](watchlist_monitor.py) | 检查 000001 和 300750，涨幅达到 5% 时在终端提醒 |
| 生成报告 | [report](report.py) | 把 600519 的收盘价、均线和趋势保存为 Markdown |
| 记录与复盘 | [trade-journal](trade_journal.py) | 记录这次判断，复盘已经满 30 天的信号 |
| 转换代码 | [astock-utils](astock_utils.py) | 将 sh600519 转成六位代码，判断所属市场 |
| 查看缓存 | [astock-cache](astock_cache.py) | 本地缓存了多少份 K 线，占用多少空间？ |

<a id="examples"></a>

## 🔎 从选股到复盘

以下命令在仓库根目录运行。先激活虚拟环境，Windows 使用 `.\.venv\Scripts\Activate.ps1`，macOS / Linux 使用 `source .venv/bin/activate`。也可以像安装时一样直接指定虚拟环境里的 Python。

### 1 · 按估值和技术条件筛选

```bash
python screener.py list
python screener.py screen --where "0<pe<20 and pb<2 and total_mv>50" --signals above_ma20 --top 10
```

这条命令筛选市盈率为正且低于 20、市净率低于 2、总市值超过 50 亿元且收盘价高于 20 日均线的股票，最多展示 10 只。默认排除名称含 ST 的股票。

| 内置策略 | 规则 |
|---|---|
| `value` | 0 < PE < 20、PB < 2、总市值 > 50 亿元 |
| `small_cap` | 总市值在 20 亿到 100 亿元之间 |
| `momentum` | 近 5 个交易日涨幅超过 5%，近 20 个交易日涨幅为正 |

用 `--codes 000001,600519,300750` 可限定候选池。程序仍会先获取完整市场快照，再对候选股票计算指标。当前行情字段不含 ROE 和 PS。

### 2 · 检查一只股票的走势

```bash
python astock_data_source.py get-kline --code 600519 --days 120
python stock_technical_analysis.py full 600519 --days 120
```

只想看其中一项时，把 `full` 换成 `trend`（趋势）、`patterns`（K 线形态）、`obs`（超买超卖）或 `sp`（支撑与压力）。在 Codex 中可以要求只返回截止日、关键指标和判断依据，减少长表格占用的上下文。

### 3 · 设置自选股提醒

```bash
python watchlist_monitor.py init
```

编辑生成的 `watchlist.yaml`。股票代码请加引号，避免丢失开头的零。

```yaml
stocks:
  - code: "000001"
    name: 平安银行
  - code: "600519"
    name: 贵州茅台

alerts:
  pct_change_up: 5.0
  pct_change_down: -3.0
```

```bash
# 检查一次
python watchlist_monitor.py monitor --config watchlist.yaml

# 每 30 秒检查一次，按 Ctrl+C 停止
python watchlist_monitor.py loop --config watchlist.yaml --interval 30
```

告警显示在当前终端，关闭进程后停止。轮询间隔只决定查询频率，数据源可能延迟。

### 4 · 生成个股报告或市场日报

```bash
python report.py stock 600519 --save research-600519.md
python report.py daily --save market.md
```

**个股报告**包含日线来源、日期、收盘价、MA5、MA20 和均线排列。**市场日报**统计上涨、下跌、平盘和数据缺失的股票数量。省略 `--save` 可直接在终端阅读，保存时会拒绝覆盖同名文件。

### 5 · 记录判断，30 天后复盘

```bash
python trade_journal.py record --code 600519 --signal "收盘站上 MA20" --action hold
python trade_journal.py review
python trade_journal.py stats
```

记录保存在工作目录的 `journal/` 下。满 30 个自然日后运行 `review`，程序会查找到期日或之后首个可用交易日的收盘价。默认用记录日或之前最近的收盘价作为基准，也可以用 `--current-price` 指定记录价。

复盘只查最近 120 根日线。历史不足或到期后 15 天内无可用行情时会跳过。统计结果是记录数量，区间涨跌不代表实际交易收益。

<a id="data"></a>

## 📊 数据来源与口径

| 数据 | 来源 | 阅读时注意 |
|---|---|---|
| 单股报价 | 腾讯财经优先，新浪财经备用 | 腾讯取最新日线，可能滞后于盘中盘口 |
| 历史日线 | 腾讯财经优先，备用源通过 AKShare 读取新浪 | 默认前复权，成交量以股计 |
| 全市场快照 | 新浪财经分页接口 | 筛选和日报会核对完整性，缺页时停止 |
| 研究记录 | 本地 JSONL 文件 | 复盘时使用股票代码查询公开行情 |

**交易日和抓取时间要分开看。** 周末查到的最新日线可能来自上周五。市场日报显示抓取时间，接口没有提供可核实的统一交易日。请勿把抓取时间当作收盘日期。

<a id="faq"></a>

## 💬 常见问题

**安装后为什么找不到技能？**  
重启 Codex 并新开会话。检查安装输出是否显示“跳过已有目录”，再查看对应 `SKILL.md` 里的解释器和脚本路径。

**为什么单股查询成功，全市场筛选却失败？**  
两者使用不同接口。全市场需要多次分页请求，可能遇到限流。稍后重试即可。技术筛选还要逐股取日线，可先缩小候选池。

**怎样查看缓存和命令参数？**  
运行 `python astock_cache.py kline-stats` 查看 K 线缓存。每个脚本都可加 `--help`。缓存位于 `~/.stock-codex/cache/`，只使用自己生成的缓存文件。

**开发者从哪里开始？**  
[common.py](common.py) 定义技能清单和模块加载方式，[install.py](install.py) 生成 Codex 入口。修改行情字段时，建议同时检查筛选器、报告和自选股模块中的单位与日期。

## 📜 来源与许可

基于 [ZICXR/A-Stock-Skills](https://github.com/ZICXR/A-Stock-Skills) 重构，保留上游版权声明，沿用 [MIT 许可证](LICENSE)。

本项目仅用于公开行情查询与投资研究。技术信号由规则计算，不构成投资建议。
