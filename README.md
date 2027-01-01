# Stock Skills for Codex

用中文向 Codex 查询 A 股行情、分析个股、筛选股票和记录研究判断。8 个技能共用腾讯与新浪的公开数据，无需 API 密钥，不连接券商或执行交易。

## 安装

建议使用 Python 3.12。在终端运行以下命令。

```sh
git clone https://github.com/ByteZenith-cpu/Stock-Skills-for-codex.git
cd Stock-Skills-for-codex
python -m venv .venv
```

Windows PowerShell 继续运行

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe install.py
```

macOS / Linux 使用

```sh
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python install.py
```

安装器在 ~/.codex/skills 下生成 8 份 SKILL.md，跳过同名目录。保留项目目录和虚拟环境。重启 Codex 后试试「用 $stock-technical-analysis 分析 600519 最近 120 根日线，标明来源和截止日」。

## 直接运行

激活虚拟环境后，在项目目录运行。各脚本支持 `--help`。

| 技能 | 命令 |
|---|---|
| astock-data-source | `python astock_data_source.py get-realtime --code 600519` |
| astock-utils | `python astock_utils.py market 600519` |
| astock-cache | `python astock_cache.py kline-stats` |
| stock-technical-analysis | `python stock_technical_analysis.py full 600519 --days 120` |
| screener | `python screener.py screen --where "0<pe<20 and pb<2" --top 10` |
| watchlist-monitor | `python watchlist_monitor.py monitor --codes 000001,600519` |
| trade-journal | `python trade_journal.py record --code 600519 --signal MA20 --action hold` |
| report | `python report.py stock 600519 --save research.md` 或 `python report.py daily` |

## 数据和限制

- 单股优先腾讯最新日线，可能晚于盘口。新浪提供备用报价和历史日线。使用 `python astock_data_source.py get-kline --code 600519 --days 60` 查看日期和价格。成交量单位为股。
- 筛选器使用新浪分页快照，默认排除 ST，市值单位为亿元。可加 `--signals above_ma20`。技术筛选会逐股请求，可能较慢。日报统计市场广度，缺页时停止。抓取时间不代表交易日。
- 用 `python watchlist_monitor.py init` 生成 watchlist.yaml，修改代码和阈值后运行 `python watchlist_monitor.py loop --interval 30`。告警显示在终端，Ctrl+C 停止。
- 日志写入工作目录 journal/。用 `python trade_journal.py review` 复盘满 30 个自然日的信号，以到期日起首个可用交易日为准。只查最近 120 根日线，历史不足时跳过。区间涨跌不等于实盘收益。
- 请将自选配置、研究记录和报告保留在本地。只使用自己生成的缓存。公开接口可能限流，遇到空结果请检查网络和数据日期。

## 来源

基于 [ZICXR/A-Stock-Skills](https://github.com/ZICXR/A-Stock-Skills) 重构。公共加载和技能清单见 [common.py](common.py)，安装逻辑见 [install.py](install.py)。沿用 [MIT 许可证](LICENSE)。
