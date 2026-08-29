"""
Pydantic models for stock fundamentals.
Keeping this strictly typed means the LLM agents downstream
never have to guess about data shape - and bad/missing data
gets caught here, not three steps later inside a prompt.
"""

from pydantic import BaseModel, Field
from typing import Optional
from datetime import date


class FundamentalMetrics(BaseModel):
    ticker: str                          # e.g. "TCS.NS"
    company_name: str
    sector: str
    industry: Optional[str] = None

    eps: Optional[float] = None                    # Earnings per share
    pe_ratio: Optional[float] = None                # Price to Earnings
    revenue_growth_yoy: Optional[float] = None      # % YoY
    net_profit_margin: Optional[float] = None       # % 
    roe: Optional[float] = None                     # Return on Equity, useful bonus signal
    market_cap: Optional[float] = None

    as_of_date: date
    source: str = "yfinance"                        # tracks provenance - important once you add more sources


class PeerComparison(BaseModel):
    ticker: str
    sector: str
    peer_tickers: list[str]
    sector_avg_pe: Optional[float] = None
    sector_avg_net_margin: Optional[float] = None
    pe_vs_sector_ratio: Optional[float] = None   # target P/E ÷ sector avg P/E - raw ratio, not bucketed
    relative_valuation: Optional[str] = None      # human-readable label derived FROM the ratio, for display only


class FundamentalFetchError(BaseModel):
    ticker: str
    error: str
