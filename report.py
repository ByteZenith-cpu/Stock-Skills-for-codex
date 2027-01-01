"""Markdown reports from public market data."""
import argparse
from datetime import datetime
from pathlib import Path
import astock_data_source as ds


def daily():
    market = ds.get_realtime_all()
    ds.require_complete_market(market)
    p = market["pct_change"]
    return (f"# A 股市场广度 | 新浪财经\n\n抓取时间 {datetime.now().astimezone().isoformat()} "
            f"（接口未核实交易日）\n\n共 {len(p)} 只，上涨 {(p>0).sum()}，"
            f"下跌 {(p<0).sum()}，平盘 {(p==0).sum()}，缺失 {p.isna().sum()}。")


def stock(code):
    bars = ds.get_kline(code, 120)
    if len(bars) < 20:
        raise ValueError("不足 20 根日线")
    price = bars.close.iloc[-1]
    ma5, ma20 = (bars.close.tail(n).mean() for n in (5, 20))
    trend = "多头排列" if price > ma5 > ma20 else "空头排列" if price < ma5 < ma20 else "交错"
    return (f"# {code} 技术研究\n\n{bars.attrs.get('source')} · {bars.date.iloc[-1]:%Y-%m-%d} · 前复权日线\n\n"
            f"收盘 {price:.2f} 元，MA5 {ma5:.2f}，MA20 {ma20:.2f}。均线状态为{trend}。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="mode", required=True)
    commands.add_parser("stock").add_argument("code", type=ds.normalize_code)
    commands.add_parser("daily")
    for command in commands.choices.values():
        command.add_argument("--save", type=Path)
    args = parser.parse_args()
    result = daily() if args.mode == "daily" else stock(args.code)
    if args.save:
        with args.save.open("x", encoding="utf8") as stream:
            stream.write(result)
    print(result)
