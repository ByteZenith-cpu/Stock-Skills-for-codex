#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Local AI-signal journal. Records are user-entered; this module never places orders."""

import argparse
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

SKILLS_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(SKILLS_ROOT))
from common import load_skill


def journal_path(directory: str = "./journal") -> Path:
    path = Path(directory).expanduser()
    path.mkdir(parents=True, exist_ok=True)
    return path


def _append(directory: str, name: str, payload: dict) -> None:
    path = journal_path(directory) / name
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(payload, ensure_ascii=False) + "\n")


def _read(directory: str, name: str) -> list[dict]:
    path = journal_path(directory) / name
    if not path.exists():
        return []
    rows = []
    with path.open("r", encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                print(f"跳过无效记录 {path}:{line_no}: {exc}", file=sys.stderr)
    return rows


def record_signal(code: str, signal: str, action: str, target_price: Optional[float] = None,
                  current_price: Optional[float] = None, note: str = "",
                  directory: str = "./journal") -> dict:
    code = load_skill("01-infra/astock-data-source").normalize_code(code)
    if current_price is not None and current_price <= 0:
        raise ValueError("价格必须为正")
    now = datetime.now().astimezone()
    entry = {
        "type": "signal", "code": code, "signal": signal, "action": action,
        "target_price": target_price, "current_price": current_price, "note": note,
        "recorded_at": now.isoformat(), "review_after": (now + timedelta(days=30)).isoformat(),
    }
    _append(directory, "signals.jsonl", entry)
    print(f"已记录 {code}；可在 {entry['review_after'][:10]} 后复盘。")
    return entry


def fill_trade(code: str, price: float, shares: int, action: str = "buy",
               directory: str = "./journal") -> dict:
    code = load_skill("01-infra/astock-data-source").normalize_code(code)
    if price <= 0 or shares <= 0:
        raise ValueError("成交价和数量必须大于 0")
    entry = {
        "type": "manual_fill", "code": code, "price": price, "shares": shares,
        "action": action, "recorded_at": datetime.now().astimezone().isoformat(),
    }
    _append(directory, "fills.jsonl", entry)
    print(f"已记录手动输入的成交：{code} {action} {shares} 股，金额 {price * shares:,.2f} 元。")
    return entry


def _close_on_or_after(df, day: datetime) -> Optional[tuple[datetime, float]]:
    dates = df["date"].map(lambda value: value.to_pydatetime() if hasattr(value, "to_pydatetime") else value)
    for index, value in enumerate(dates):
        if value.date() >= day.date():
            return value, float(df.iloc[index]["close"])
    return None


def review(directory: str = "./journal", as_of: Optional[str] = None) -> list[dict]:
    now = datetime.fromisoformat(as_of) if as_of else datetime.now().astimezone()
    signals = _read(directory, "signals.jsonl")
    previous = {(item.get("code"), item.get("recorded_at")) for item in _read(directory, "reviews.jsonl")}
    reviewed = []
    for entry in signals:
        if entry.get("review_after") in (None, ""):
            continue
        due = datetime.fromisoformat(entry["review_after"])
        if due > now:
            continue
        ds = load_skill("01-infra/astock-data-source")
        bars = ds.get_kline(entry["code"], days=120)
        if bars is None or bars.empty or "date" not in bars or "close" not in bars:
            continue
        baseline = entry.get("current_price")
        if baseline is None:
            recorded = datetime.fromisoformat(entry["recorded_at"])
            bars_before = bars[bars["date"] <= recorded.replace(tzinfo=None)]
            if bars_before.empty:
                continue
            baseline = float(bars_before.iloc[-1]["close"])
        outcome = _close_on_or_after(bars, due.replace(tzinfo=None))
        if outcome is None or outcome[0].date() > now.date() or (outcome[0].date() - due.date()).days > 15:
            continue
        date, close = outcome
        move = (close - float(baseline)) / float(baseline) * 100
        action = entry.get("action", "hold")
        signed_return = -move if action == "sell" else move if action == "buy" else 0.0
        reviewed.append({**entry, "review_date": date.strftime("%Y-%m-%d"),
                         "review_close": close, "return_pct": move,
                         "signal_return_pct": signed_return})
    for item in reviewed:
        key = (item.get("code"), item.get("recorded_at"))
        if key not in previous:
            _append(directory, "reviews.jsonl", item)
    print("代码     建议   记录价      复盘日      复盘收盘    区间涨跌")
    if not reviewed:
        print("暂无到期且有足够 K 线的记录。")
    for item in reviewed:
        baseline = item.get("current_price") or "历史收盘"
        print(f"{item['code']}  {item['action']:<5} {str(baseline):<10} {item['review_date']}  "
              f"{item['review_close']:<10.2f} {item['return_pct']:+.2f}%")
    return reviewed


def stats(directory: str = "./journal") -> dict:
    signals = _read(directory, "signals.jsonl")
    fills = _read(directory, "fills.jsonl")
    reviewed = _read(directory, "reviews.jsonl")
    result = {"signals": len(signals), "manual_fills": len(fills), "reviewed": len(reviewed)}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="记录研究信号和手动输入成交；不连接券商")
    parser.add_argument("--dir", default="./journal", help="本地记录目录，默认当前目录下 journal/")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("record", help="记录一条 AI 研究信号")
    p.add_argument("--code", required=True)
    p.add_argument("--signal", required=True)
    p.add_argument("--action", choices=["buy", "sell", "hold"], default="hold")
    p.add_argument("--target-price", type=float)
    p.add_argument("--current-price", type=float)
    p.add_argument("--note", default="")
    p = sub.add_parser("fill", help="记录用户手动输入的成交信息")
    p.add_argument("--code", required=True)
    p.add_argument("--price", type=float, required=True)
    p.add_argument("--shares", type=int, required=True)
    p.add_argument("--action", choices=["buy", "sell"], default="buy")
    sub.add_parser("review", help="对到期信号读取公开历史行情并计算区间变化")
    sub.add_parser("stats", help="统计本地记录数量")
    args = parser.parse_args()
    if args.cmd == "record":
        record_signal(args.code, args.signal, args.action, args.target_price,
                      args.current_price, args.note, args.dir)
    elif args.cmd == "fill":
        fill_trade(args.code, args.price, args.shares, args.action, args.dir)
    elif args.cmd == "review":
        review(args.dir)
    elif args.cmd == "stats":
        stats(args.dir)


if __name__ == "__main__":
    main()
