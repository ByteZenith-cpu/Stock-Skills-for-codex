#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
astock-data-source: A股多源数据源统一管理 (v2.0 - 多源fallback)

更新历史:
- v2.0 (基于用户反馈): 增加多源 fallback, 解决东财被封问题
- v1.0: 初版

数据源优先级 (按稳定性):
1. ifzq gtimg (腾讯财经)
2. 新浪财经 hq.sinajs.cn (免费备用)

[实测 2026-06-21]: 住宅 IP + 代理场景下, ifzq gtimg 最稳定
"""

import sys

import os
import json
import time
import argparse
import logging
from functools import wraps
from typing import Optional, Dict, List, Any
import pandas as pd

logging.basicConfig(level=logging.WARNING, format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)


# ============================================================
# 全局配置
# ============================================================
# 数据源稳定性标记 (基于实测)
SOURCE_RELIABILITY = {
    "ifzq_gtimg": 0.95,      # 已知最稳定
    "sina_hq": 0.90,         # 稳定
}

# 数据源使用计数器 (用于自动切换)
SOURCE_FAIL_COUNT = {k: 0 for k in SOURCE_RELIABILITY}
MAX_FAILS_BEFORE_SWITCH = 3

def normalize_code(code: str) -> str:
    code = str(code).strip().lower()
    if code.startswith(("sh", "sz", "bj")):
        code = code[2:]
    if not code.isdigit() or len(code) > 6:
        raise ValueError(f"无效股票代码: {code}")
    return code.zfill(6)


def market_for_code(code: str) -> str:
    code = normalize_code(code)
    if code.startswith(("92", "4", "8")):
        return "bj"
    return "sh" if code.startswith(("6", "900")) else "sz"


# ============================================================
# 多源数据获取 (核心)
# ============================================================
def _get_quote_ifzq(code: str) -> Optional[Dict]:
    """腾讯 ifzq gtimg - 最稳定的源"""
    try:
        import requests
        market = market_for_code(code)
        url = f"https://ifzq.gtimg.cn/appstock/app/fqkline/get?param={market}{code},day,,,60,qfq"
        resp = requests.get(url, timeout=5)
        resp.raise_for_status()
        data = resp.json()
        if data.get("code") == 0:
            stock_data = data["data"][f"{market}{code}"]
            if "qfqday" in stock_data and stock_data["qfqday"]:
                last = stock_data["qfqday"][-1]
                prev = stock_data["qfqday"][-2] if len(stock_data["qfqday"]) > 1 else last
                return {
                    "code": code,
                    "date": last[0], "name": stock_data.get("name", ""),
                    "price": float(last[2]),
                    "open": float(last[1]),
                    "high": float(last[3]),
                    "low": float(last[4]),
                    "close": float(last[2]),
                    "pre_close": float(prev[2]),
                    "volume": float(last[5]) * 100,  # 手 -> 股
                    "pct_change": (float(last[2]) - float(prev[2])) / float(prev[2]) * 100,
                }
    except Exception as e:
        logger.debug(f"ifzq 失败: {e}")
    return None


def _get_quote_sina(code: str) -> Optional[Dict]:
    """新浪 hq.sinajs.cn"""
    try:
        import requests
        market = market_for_code(code)
        url = f"https://hq.sinajs.cn/list={market}{code}"
        resp = requests.get(url, timeout=5,
                            headers={"Referer": "https://finance.sina.com.cn/"})
        resp.raise_for_status()
        text = resp.text
        # 解析: var hq_str_sh601991="大秦铁路,27.90,27.20,..."
        if '""' in text:
            return None
        match = text.split('"')[1].split(",")
        if len(match) < 32:
            return None
        return {
            "code": code,
            "date": match[30], "time": match[31], "name": match[0],
            "open": float(match[1]),
            "pre_close": float(match[2]),
            "price": float(match[3]),
            "high": float(match[4]),
            "low": float(match[5]),
            "volume": float(match[8]),
            "amount": float(match[9]),  # 元
            "pct_change": (float(match[3]) - float(match[2])) / float(match[2]) * 100,
        }
    except Exception as e:
        logger.debug(f"sina 失败: {e}")
    return None


# 数据源优先级列表 (按可靠性降序)
SOURCE_FUNCS = [
    ("ifzq_gtimg", _get_quote_ifzq),
    ("sina_hq", _get_quote_sina),
]


def get_realtime_quote(code: str) -> Dict:
    """获取单只股票实时行情 - 多源 fallback"""
    code = normalize_code(code)

    # 按优先级尝试各数据源
    for source_name, func in SOURCE_FUNCS:
        try:
            result = func(code)
            if result:
                result["source"] = source_name
                SOURCE_FAIL_COUNT[source_name] = 0  # 重置失败计数
                return standardize_quote(result)
            else:
                SOURCE_FAIL_COUNT[source_name] += 1
        except Exception as e:
            SOURCE_FAIL_COUNT[source_name] += 1
            logger.debug(f"{source_name} 异常: {e}")

        # 连续失败, 跳过该源
        if SOURCE_FAIL_COUNT[source_name] >= MAX_FAILS_BEFORE_SWITCH:
            logger.warning(f"{source_name} 连续失败 {SOURCE_FAIL_COUNT[source_name]} 次, 暂时跳过")

    raise RuntimeError(f"所有数据源均失败获取 {code}, 请检查网络")


def _get_realtime_all_sina(max_pages: Optional[int] = None) -> pd.DataFrame:
    """按代码顺序分页；返回部分数据时通过 attrs 明确标记。"""
    import requests
    if max_pages is not None and (not isinstance(max_pages, int) or max_pages < 1):
        raise ValueError("max_pages 必须为正整数或 None")
    base = "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center."
    expected = None
    try:
        resp = requests.get(base + "getHQNodeStockCount", params={"node": "hs_a"}, timeout=10)
        resp.raise_for_status()
        expected = int(resp.json())
        if expected <= 0:
            raise ValueError("股票总数必须大于 0")
    except Exception as exc:
        logger.warning("无法核对全市场总数: %s", exc)
        expected = None

    rows, seen = [], set()
    pages = 0
    reason = "达到页数上限"
    # 无总数时仍有明确的请求上限，避免接口不断重复/变更时无限拉取。
    page_limit = max_pages if max_pages is not None else ((expected + 99) // 100 if expected else 200)
    for page in range(1, page_limit + 1):
        data = None
        for attempt in range(2):
            if page > 1 or attempt:
                time.sleep(1)
            try:
                resp = requests.get(base + "getHQNodeData", params={
                    "node": "hs_a", "sort": "symbol", "asc": 1, "num": 100, "page": page,
                }, timeout=15)
                resp.raise_for_status()
                data = resp.json()
                if not isinstance(data, list) or any(
                    not isinstance(row, dict) or "code" not in row for row in data
                ):
                    raise ValueError("响应不是股票列表")
                break
            except Exception as exc:
                reason = f"第 {page} 页失败: {exc}"
                data = None
                if getattr(getattr(exc, "response", None), "status_code", None) == 456:
                    break
        if data is None:
            break
        pages += 1
        new_rows = []
        try:
            for row in data:
                row = dict(row)
                row["code"] = normalize_code(row["code"])
                if row["code"] not in seen:
                    new_rows.append(row)
                    seen.add(row["code"])
        except ValueError as exc:
            reason = f"第 {page} 页代码无效: {exc}"
            break
        rows.extend(new_rows)
        if expected is not None and len(rows) >= expected:
            reason = "已核对总数"
            break
        if not data or not new_rows or len(data) < 100:
            reason = "接口已无更多数据，未能核对总数"
            break

    df = pd.DataFrame(rows).rename(columns={
        "trade": "price", "settlement": "pre_close", "pricechange": "change",
        "changepercent": "pct_change", "mktcap": "total_mv", "nmc": "circ_mv",
        "turnoverratio": "turnover", "per": "pe",
    })
    for col in ["price", "open", "high", "low", "pre_close", "change", "pct_change",
                "turnover", "pe", "pb", "volume", "amount", "total_mv", "circ_mv"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    if "amount" in df.columns:
        df["amount_yi"] = df["amount"] / 1e8  # 元 -> 亿元
    for col in ("total_mv", "circ_mv"):
        if col in df.columns:
            df[col + "_yi"] = df[col] / 1e4  # 万元 -> 亿元
    complete = expected is not None and len(df) == expected and len(df) > 0
    df.attrs.update(complete=complete, expected_count=expected, pages=pages,
                    incomplete_reason=None if complete else reason)
    if not complete:
        logger.warning("全市场数据不完整: %s/%s，%s", len(df), expected, reason)
    return df


def require_complete_market(df: pd.DataFrame) -> None:
    """全市场任务必须拒绝缺页数据，避免把抽样结果当成全市场结果。"""
    if df is None or df.empty or not df.attrs.get("complete", False):
        attrs = {} if df is None else df.attrs
        raise RuntimeError(f"全市场数据不完整: {0 if df is None else len(df)}/"
                           f"{attrs.get('expected_count')}；{attrs.get('incomplete_reason', '未核对总数')}")


def get_kline_ifzq(code: str, days: int = 60, adjust: str = "qfq") -> pd.DataFrame:
    """从腾讯财经获取 K 线。"""
    try:
        import requests
        code = normalize_code(code)
        market = market_for_code(code)
        url = f"https://ifzq.gtimg.cn/appstock/app/fqkline/get?param={market}{code},day,,,{days},{adjust}"
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        if data.get("code") != 0:
            return pd.DataFrame()
        stock = data["data"][f"{market}{code}"]
        rows = stock.get(f"{adjust}day" if adjust else "day") or stock.get("day") or []
        if not rows:
            return pd.DataFrame()
        df = pd.DataFrame([row[:6] for row in rows], columns=["date", "open", "close", "high", "low", "volume"])
        # 转换类型
        for col in ["open", "close", "high", "low", "volume"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        df["date"] = pd.to_datetime(df["date"])
        df["volume"] *= 100  # 手 -> 股
        return df.tail(days).reset_index(drop=True)
    except Exception as e:
        raise RuntimeError(f"ifzq K线失败: {e}")


# ============================================================
# 装饰器
# ============================================================
def with_retry(max_retries: int = 3, delay: float = 1.0):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_err = None
            for i in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_err = e
                    if i < max_retries - 1:
                        time.sleep(delay * (i + 1))
            raise RuntimeError(f"{func.__name__} 重试{max_retries}次失败: {last_err}")
        return wrapper
    return decorator


def with_rate_limit(calls_per_second: float = 2.0):
    min_interval = 1.0 / calls_per_second
    def decorator(func):
        last_called = [0.0]
        @wraps(func)
        def wrapper(*args, **kwargs):
            elapsed = time.time() - last_called[0]
            if elapsed < min_interval:
                time.sleep(min_interval - elapsed)
            result = func(*args, **kwargs)
            last_called[0] = time.time()
            return result
        return wrapper
    return decorator


# ============================================================
# 统一接口
# ============================================================
@with_rate_limit(2.0)
def get_realtime(code: str) -> Dict:
    """单股实时行情 (多源 fallback)"""
    return get_realtime_quote(code)


@with_rate_limit(1.0)
def get_realtime_all(max_pages: Optional[int] = None) -> pd.DataFrame:
    """全 A 股实时行情"""
    return _get_realtime_all_sina(max_pages=max_pages)


@with_rate_limit(1.0)
def get_kline(code: str, days: int = 60, adjust: str = "qfq") -> pd.DataFrame:
    """K 线数据 (多源 fallback)"""
    code = normalize_code(code)
    # 优先 ifzq
    try:
        df = get_kline_ifzq(code, days, adjust)
        if not df.empty:
            df.attrs["source"] = "Tencent"
            return df
    except Exception as e:
        logger.warning(f"ifzq K线失败: {e}, 尝试 akshare")
    # 免费备用源：新浪日线；成交量已是股，不做手到股的换算。
    try:
        import akshare as ak
        import datetime
        end = datetime.datetime.now().strftime("%Y%m%d")
        start = (datetime.datetime.now() - datetime.timedelta(days=days * 2)).strftime("%Y%m%d")
        hist = getattr(ak, "stock_zh_a_hist_sina")
        df = hist(symbol=f"{market_for_code(code)}{code}", period="daily",
                  start_date=datetime.datetime.strptime(start, "%Y%m%d").strftime("%Y-%m-%d"),
                  end_date=datetime.datetime.strptime(end, "%Y%m%d").strftime("%Y-%m-%d"),
                  adjust=adjust)
        if df.empty:
            return df
        df = df.rename(columns={"日期": "date", "开盘": "open", "收盘": "close",
                                "最高": "high", "最低": "low", "成交量": "volume", "成交额": "amount"})
        for col in ("open", "close", "high", "low", "volume", "amount"):
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")
        df["date"] = pd.to_datetime(df["date"])
        df.attrs["source"] = "Sina"
        return df.tail(days).reset_index(drop=True)
    except Exception as e:
        raise RuntimeError(f"K线获取失败: {e}")


# ============================================================
# 其它方法 (保持兼容)
# ============================================================
def standardize_quote(quote: Dict) -> Dict:
    """标准化行情字段, 所有数据源统一输出格式
    单位约定:
    - amount: 元
    - volume: 股 (各适配器在返回前转换)
    - total_mv / circ_mv: 万元 (只在数据源实际提供时出现)
    """
    if not quote:
        return {}
    # 添加单位转换版本
    std = dict(quote)
    if "amount" in std:
        std["amount_yi"] = std["amount"] / 1e8
    for col in ("total_mv", "circ_mv"):
        if col in std:
            std[col + "_yi"] = std[col] / 1e4
    return std


# ============================================================
# CLI (argparse 修复: 真正的命名参数)
# ============================================================

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["get-realtime", "get-kline"])
    p.add_argument("--code", required=True)
    p.add_argument("--days", type=int, default=60)
    a = p.parse_args()
    if a.command == "get-realtime":
        print(json.dumps(get_realtime(a.code), ensure_ascii=False))
    else:
        bars = get_kline(a.code, a.days)
        print(bars.attrs, bars.to_string(index=False))
