"""
Converts fundamental metrics + peer comparison into normalized 0-1 score
components. This is deliberately pure arithmetic, no LLM - the same
principle as your CMS risk model coefficient weighting: scoring logic
should be transparent, debuggable, and auditable, not a black-box LLM
judgment call for something that's fundamentally a numeric comparison.

Each component is intentionally simple and tunable. Treat these
thresholds as a starting point to refine once you have opinions about
what "good" looks like for your own strategy - they are not a
universal truth about markets.
"""

from models.fundamentals import FundamentalMetrics, PeerComparison


def score_fundamentals(metrics: FundamentalMetrics) -> float:
    """
    Basic quality score from EPS, net margin. Returns 0-1.
    (P/E is handled separately via peer_relative_value, since P/E only
    makes sense relative to peers/sector, not in isolation.)
    """
    if metrics.eps is None or metrics.net_profit_margin is None:
        return 0.5  # neutral default when data is missing - don't let a gap silently zero out a stock

    eps_score = 1.0 if metrics.eps > 0 else 0.0

    # Net margin: 0% -> 0.0, 20%+ -> 1.0, linear between
    margin_score = max(0.0, min(1.0, metrics.net_profit_margin / 20.0))

    return round((eps_score * 0.4) + (margin_score * 0.6), 3)


def score_peer_relative_value(peer_comparison: PeerComparison) -> float:
    """Undervalued relative to sector -> higher score."""
    mapping = {"undervalued": 1.0, "fair": 0.6, "overvalued": 0.2}
    return mapping.get(peer_comparison.relative_valuation, 0.5)


def score_revenue_growth(metrics: FundamentalMetrics) -> float:
    """0% growth -> 0.0, 20%+ YoY -> 1.0, linear between. Negative growth floors at 0."""
    if metrics.revenue_growth_yoy is None:
        return 0.5
    return round(max(0.0, min(1.0, metrics.revenue_growth_yoy / 20.0)), 3)
