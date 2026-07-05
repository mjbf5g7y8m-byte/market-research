import logging
import time
from pathlib import Path

import yaml
import yfinance as yf

from .database import init_db, set_meta, upsert_company
from .screener import calculate_score

logger = logging.getLogger(__name__)
CONFIG_PATH = Path(__file__).parent.parent / "config" / "exchanges.yaml"


def load_config() -> dict:
    with open(CONFIG_PATH) as f:
        return yaml.safe_load(f)


def _safe_float(val) -> float | None:
    if val is None:
        return None
    try:
        f = float(val)
        return None if f != f else f  # NaN check
    except (TypeError, ValueError):
        return None


def fetch_ticker_data(ticker: str, exchange: dict) -> dict | None:
    try:
        stock = yf.Ticker(ticker)
        info = stock.info
        if not info or info.get("regularMarketPrice") is None and info.get("currentPrice") is None:
            return None

        div_yield = _safe_float(info.get("dividendYield"))
        if div_yield and div_yield < 1:
            div_yield = div_yield * 100

        data = {
            "ticker": ticker,
            "name": info.get("shortName") or info.get("longName") or ticker,
            "exchange_code": exchange["code"],
            "country": exchange["country"],
            "sector": info.get("sector"),
            "industry": info.get("industry"),
            "currency": info.get("currency"),
            "price": _safe_float(info.get("currentPrice") or info.get("regularMarketPrice")),
            "market_cap": _safe_float(info.get("marketCap")),
            "pe": _safe_float(info.get("trailingPE") or info.get("forwardPE")),
            "pb": _safe_float(info.get("priceToBook")),
            "dividend_yield": div_yield,
            "roe": _safe_float(info.get("returnOnEquity")),
            "debt_to_equity": _safe_float(info.get("debtToEquity")),
            "profit_margin": _safe_float(info.get("profitMargins")),
            "revenue_growth": _safe_float(info.get("revenueGrowth")),
        }

        if data["roe"] and data["roe"] < 1:
            data["roe"] = data["roe"] * 100
        if data["profit_margin"] and data["profit_margin"] < 1:
            data["profit_margin"] = data["profit_margin"] * 100
        if data["revenue_growth"] and abs(data["revenue_growth"]) < 1:
            data["revenue_growth"] = data["revenue_growth"] * 100

        data["score"] = calculate_score(data)
        return data
    except Exception as e:
        logger.warning("Failed to fetch %s: %s", ticker, e)
        return None


def refresh_all(delay: float = 0.3) -> dict:
    init_db()
    config = load_config()
    results = {"ok": 0, "fail": 0, "tickers": []}

    for exchange in config["exchanges"]:
        suffix = exchange["suffix"]
        for symbol in exchange["tickers"]:
            ticker = f"{symbol}{suffix}"
            data = fetch_ticker_data(ticker, exchange)
            if data:
                upsert_company(data)
                results["ok"] += 1
                results["tickers"].append(ticker)
                logger.info("✓ %s — %s (score: %d)", ticker, data["name"], data["score"])
            else:
                results["fail"] += 1
                logger.warning("✗ %s — no data", ticker)
            time.sleep(delay)

    from datetime import datetime, timezone
    set_meta("last_refresh", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))
    return results
