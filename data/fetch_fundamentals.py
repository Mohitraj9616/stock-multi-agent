"""
Fundamentals fetcher - yfinance backend.

Design note: this is deliberately the ONLY file that knows about
yfinance specifically. Every other module talks to FundamentalMetrics
objects. When you swap to Kite Connect or a paid data vendor later,
you write one new fetcher module that returns the same model shape -
nothing downstream changes. Same idea as isolating source-specific
logic behind a stable schema in your ETL pipelines.
"""

import yfinance as yf
from datetime import date
from typing import Union
import logging

from models.fundamentals import FundamentalMetrics, FundamentalFetchError

logger = logging.getLogger(__name__)


def fetch_fundamentals(ticker: str, sector: str) -> Union[FundamentalMetrics, FundamentalFetchError]:
    """
    Fetch fundamentals for a single ticker.
    Returns a typed error object rather than raising - callers (agents)
    should handle missing data as a normal case, not an exception path,
    since real-world tickers frequently have partial data.
    """
    try:
        stock = yf.Ticker(ticker)
        info = stock.info

        if not info or info.get("regularMarketPrice") is None:
            return FundamentalFetchError(ticker=ticker, error="No data returned - ticker may be delisted or invalid")

        metrics = FundamentalMetrics(
            ticker=ticker,
            company_name=info.get("longName", ticker),
            sector=sector,
            industry=info.get("industry"),
            eps=info.get("trailingEps"),
            pe_ratio=info.get("trailingPE"),
            revenue_growth_yoy=_safe_pct(info.get("revenueGrowth")),
            net_profit_margin=_safe_pct(info.get("profitMargins")),
            roe=_safe_pct(info.get("returnOnEquity")),
            market_cap=info.get("marketCap"),
            as_of_date=date.today(),
            source="yfinance",
        )
        return metrics

    except Exception as e:
        logger.warning(f"Failed to fetch fundamentals for {ticker}: {e}")
        return FundamentalFetchError(ticker=ticker, error=str(e))


def fetch_sector_fundamentals(sector_key: str, tickers: list[str]) -> list[Union[FundamentalMetrics, FundamentalFetchError]]:
    """Fetch fundamentals for every ticker in a sector. Partial failures don't stop the batch."""
    results = []
    for ticker in tickers:
        result = fetch_fundamentals(ticker, sector_key)
        results.append(result)
    return results


def _safe_pct(value):
    """yfinance returns growth/margin fields as decimals (0.15 = 15%). Normalize to percentage points."""
    if value is None:
        return None
    return round(value * 100, 2)
