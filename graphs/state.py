"""
Shared state that flows through every node in the graph.
Using a TypedDict (LangGraph's standard pattern) rather than passing
loose args between functions - every node reads/writes a well-defined
shape, same discipline as your Airflow DAGs passing typed context
between tasks instead of ad-hoc XComs.
"""

from typing import TypedDict, Optional
from models.fundamentals import FundamentalMetrics, FundamentalFetchError, PeerComparison
from models.macro import MacroSignal


class ScoredStock(TypedDict):
    ticker: str
    company_name: str
    fundamental_score: float
    peer_relative_value: float
    revenue_growth_trend: float
    macro_score: float
    composite_score: float
    shortlisted: bool
    metrics: FundamentalMetrics
    peer_comparison: PeerComparison


class PipelineState(TypedDict, total=False):
    sector: str
    tickers: list[str]
    
    fundamentals_results: list  # list[FundamentalMetrics | FundamentalFetchError]
    macro_signal: Optional[MacroSignal]

    scored_stocks: list[ScoredStock]
    shortlist: list[ScoredStock]
