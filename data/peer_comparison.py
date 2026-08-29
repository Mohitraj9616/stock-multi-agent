"""
Peer comparison - computed deterministically from fetched fundamentals,
never guessed by an LLM. The agent's job later is to INTERPRET these
numbers (e.g. "P/E is 20% below sector average"), not calculate them.
"""

from typing import Union
from statistics import mean

from models.fundamentals import FundamentalMetrics, FundamentalFetchError, PeerComparison


def compute_peer_comparison(
    target: FundamentalMetrics,
    sector_results: list[Union[FundamentalMetrics, FundamentalFetchError]],
) -> PeerComparison:
    """Compare one stock's fundamentals against the sector average, excluding itself and any failed fetches."""
    peers = [
        r for r in sector_results
        if isinstance(r, FundamentalMetrics) and r.ticker != target.ticker
    ]

    peer_pes = [p.pe_ratio for p in peers if p.pe_ratio is not None]
    peer_margins = [p.net_profit_margin for p in peers if p.net_profit_margin is not None]

    sector_avg_pe = round(mean(peer_pes), 2) if peer_pes else None
    sector_avg_margin = round(mean(peer_margins), 2) if peer_margins else None

    pe_vs_sector_ratio = None
    relative_valuation = None
    if target.pe_ratio is not None and sector_avg_pe:
        pe_vs_sector_ratio = round(target.pe_ratio / sector_avg_pe, 3)
        # Label is derived from the same ratio the score uses - just a human-readable view of it
        if pe_vs_sector_ratio < 0.85:
            relative_valuation = "undervalued"
        elif pe_vs_sector_ratio > 1.15:
            relative_valuation = "overvalued"
        else:
            relative_valuation = "fair"

    return PeerComparison(
        ticker=target.ticker,
        sector=target.sector,
        peer_tickers=[p.ticker for p in peers],
        sector_avg_pe=sector_avg_pe,
        sector_avg_net_margin=sector_avg_margin,
        pe_vs_sector_ratio=pe_vs_sector_ratio,
        relative_valuation=relative_valuation,
    )
