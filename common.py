import importlib

SKILLS = {
    "astock-data-source": ("查询 A 股行情和日线", "get-realtime --code 600519 或 get-kline --code 600519 --days 60"),
    "astock-utils": ("转换证券代码和判断市场", "market 600519"),
    "astock-cache": ("查看 A 股本地缓存", "kline-stats"),
    "stock-technical-analysis": ("分析 A 股趋势、MACD、KDJ 和支撑压力", "full 600519 --days 120"),
    "screener": ("按估值、市值和技术信号筛选 A 股", 'screen --where "0<pe<20 and pb<2" --top 10'),
    "watchlist-monitor": ("检查自选股和本地阈值告警", "monitor --codes 000001,600519 或 init 后用 monitor"),
    "trade-journal": ("记录研究信号和复盘", "record --code 600519 --signal MA20 或 review 或 stats"),
    "report": ("生成 A 股个股报告或全市场涨跌家数日报", "stock 600519 或 daily"),
}


def load_skill(path):
    name = path.split("/")[-1]
    if name not in SKILLS:
        raise ValueError(name)
    return importlib.import_module(name.replace("-", "_"))
