"""
Converts fundamental metrics + peer comparison into normalized 0-1 score
components. Pure arithmetic, no LLM - same principle as your CMS risk
model coefficient weighting: scoring should be transparent and auditable.

v2 changes from the first pass:
- peer-relative-value and revenue-growth are now continuous, not bucketed
  (a stock 2% cheaper than sector avg no longer scores identically to
  one 40% cheaper)
- ROE is now part of the fundamental score (was fetched but unused)
- missing/incomplete data now scales the score DOWN instead of quietly
  defaulting to a neutral 0.5 - "we don't know" is not "average"
"""

from models.fundamentals import FundamentalMetrics, PeerComparison

# Required fields for a "complete" fundamentals record - used for the
# data-completeness penalty. NOTE: ROE is deliberately excluded here.
# yfinance does not provide returnOnEquity/returnOnAssets at all for NSE
# tickers (confirmed: the key is absent from the response, not null) -
# that's a data-source limitation affecting every NSE stock equally, not
# a per-stock data-quality signal, so it shouldn't be penalized as one.
# Revisit if you switch to a data source that reliably provides ROE for
# NSE (or compute it manually from balance-sheet net income / equity).
REQUIRED_FIELDS = ["eps", "pe_ratio", "revenue_growth_yoy", "net_profit_margin"]


def data_completeness(metrics: FundamentalMetrics) -> float:
    """Fraction (0-1) of required fundamental fields that are actually present."""
    present = sum(1 for f in REQUIRED_FIELDS if getattr(metrics, f, None) is not None)
    return round(present / len(REQUIRED_FIELDS), 3)


def score_fundamentals(metrics: FundamentalMetrics) -> float:
    """
    Quality score from EPS sign and net margin.

    ROE is deliberately NOT included here - yfinance doesn't provide it
    for NSE tickers at all (confirmed via debug_yfinance_fields.py: the
    key is entirely absent from the API response, not just null). If you
    later add a data source that reliably reports ROE for NSE (or compute
    it manually from balance-sheet financials), reintroduce it as a third
    weighted component here.
    """
    eps_score = 1.0 if (metrics.eps is not None and metrics.eps > 0) else 0.0

    # Net margin: 0% -> 0.0, 20%+ -> 1.0, linear
    margin_score = _linear_scale(metrics.net_profit_margin, low=0, high=20)

    raw = (eps_score * 0.25) + (margin_score * 0.75)
    return round(raw, 3)


def score_peer_relative_value(peer_comparison: PeerComparison) -> float:
    """
    Continuous score from the P/E-vs-sector-average ratio, centered at 0.5
    for "fair" (ratio == 1.0). Cheaper than peers -> higher score.

    ratio 0.5 (50% cheaper than sector avg) -> 1.0
    ratio 1.0 (in line with sector avg)     -> 0.5
    ratio 1.5+ (50% pricier than sector avg)-> 0.0
    """
    ratio = peer_comparison.pe_vs_sector_ratio
    if ratio is None:
        return 0.4  # slightly below neutral - we couldn't verify valuation, don't reward that

    score = 1.5 - ratio
    return round(max(0.0, min(1.0, score)), 3)


def score_revenue_growth(metrics: FundamentalMetrics) -> float:
    """
    Continuous score with a wider window than a hard 0/20 cutoff, so
    moderate decline and severe decline aren't both flattened to 0:

    -10% YoY or worse -> 0.0
      0% YoY           -> ~0.29
    +25% YoY or better -> 1.0
    """
    return _linear_scale(metrics.revenue_growth_yoy, low=-10, high=25)


def apply_completeness_penalty(raw_composite: float, metrics: FundamentalMetrics) -> tuple[float, float]:
    """
    Scale the composite score down proportionally to missing data, floored
    at 0.3x so a single missing field (e.g. ROE not reported this quarter)
    doesn't unfairly gut an otherwise well-covered stock, while a mostly-
    empty record gets meaningfully penalized rather than defaulted to average.

    Returns (adjusted_score, completeness) so callers can display both.
    """
    completeness = data_completeness(metrics)
    multiplier = max(0.3, completeness)
    return round(raw_composite * multiplier, 3), completeness


def _linear_scale(value, low: float, high: float) -> float:
    """Map value linearly onto 0-1 between [low, high], clamped at both ends.
    Returns 0.0 (not a neutral default) when value is missing - missing data
    should never score the same as a verified-average result."""
    if value is None:
        return 0.0
    return round(max(0.0, min(1.0, (value - low) / (high - low))), 3)
