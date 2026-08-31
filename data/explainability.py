"""
Generates a human-readable explanation of WHY a stock scored the way it
did - deliberately deterministic (no LLM call here) so every sentence
traces back to an actual computed number, not a generated narrative that
could drift from the real drivers. This is the "not a black box" layer:
a user should be able to look at any composite score and immediately see
which components drove it and by how much.
"""

from typing import Optional


def _margin_quality(margin: Optional[float]) -> str:
    if margin is None:
        return "not available"
    if margin >= 15:
        return "strong"
    if margin >= 5:
        return "moderate"
    if margin > 0:
        return "thin"
    return "negative"


def _growth_quality(growth: Optional[float]) -> str:
    if growth is None:
        return "not available"
    if growth >= 15:
        return "strong"
    if growth >= 0:
        return "moderate"
    if growth >= -10:
        return "declining"
    return "sharply declining"


def _valuation_label(ratio: Optional[float]) -> str:
    if ratio is None:
        return "could not be compared to sector peers (peer P/E data unavailable)"
    if ratio < 0.85:
        pct_below = round((1 - ratio) * 100, 1)
        return f"trading {pct_below}% below the sector-average P/E - looks undervalued relative to peers"
    if ratio > 1.15:
        pct_above = round((ratio - 1) * 100, 1)
        return f"trading {pct_above}% above the sector-average P/E - appears expensive relative to peers"
    return "trading roughly in line with the sector-average P/E - fairly valued relative to peers"


def generate_explanation(
    ticker: str,
    fundamental_score: float,
    peer_relative_value: float,
    revenue_growth_trend: float,
    macro_score: float,
    composite_score: float,
    data_completeness: float,
    weights: dict,
    profile_name: str,
    eps: Optional[float],
    pe_ratio: Optional[float],
    sector_avg_pe: Optional[float],
    pe_vs_sector_ratio: Optional[float],
    revenue_growth_yoy: Optional[float],
    net_profit_margin: Optional[float],
    macro_signal: Optional[str],
    macro_reasoning: Optional[str],
) -> dict:
    """
    Returns a dict with:
      - bullets: plain-language explanation, one line per factor
      - contributions: how much each component actually added to the
        composite score (score x weight), so the arithmetic is fully visible
      - weights_used / profile_used: which weighting profile applied
    """
    bullets = []

    # Fundamentals
    margin_desc = _margin_quality(net_profit_margin)
    margin_text = f"{net_profit_margin}%" if net_profit_margin is not None else "unavailable"
    eps_text = "positive" if (eps is not None and eps > 0) else ("negative" if eps is not None else "unavailable")
    bullets.append(
        f"Fundamental quality ({fundamental_score}): net profit margin is {margin_desc} at {margin_text}, "
        f"EPS is {eps_text}."
    )

    # Peer valuation
    bullets.append(
        f"Peer valuation ({peer_relative_value}): P/E of {pe_ratio if pe_ratio is not None else 'N/A'} vs. "
        f"sector average of {sector_avg_pe if sector_avg_pe is not None else 'N/A'} - "
        f"{_valuation_label(pe_vs_sector_ratio)}."
    )

    # Revenue growth
    growth_desc = _growth_quality(revenue_growth_yoy)
    growth_text = f"{revenue_growth_yoy}%" if revenue_growth_yoy is not None else "unavailable"
    bullets.append(
        f"Revenue growth ({revenue_growth_trend}): YoY growth is {growth_desc} at {growth_text}."
    )

    # Macro
    if macro_signal:
        macro_note = f" — {macro_reasoning}" if macro_reasoning else ""
        bullets.append(f"Sector macro environment ({macro_score}): signal is '{macro_signal}'{macro_note}")
    else:
        bullets.append(f"Sector macro environment ({macro_score}): no macro signal available.")

    # Data completeness caveat
    if data_completeness < 1.0:
        bullets.append(
            f"⚠️ Only {int(data_completeness * 100)}% of expected fundamental fields were available for this "
            f"stock — the composite score below has already been scaled down to reflect that gap."
        )

    # Contribution breakdown - the actual arithmetic, fully visible
    contributions = [
        {"label": "Fundamental Quality", "score": fundamental_score, "weight": weights["fundamental_score"],
         "contribution": round(fundamental_score * weights["fundamental_score"], 3)},
        {"label": "Peer Valuation", "score": peer_relative_value, "weight": weights["peer_relative_value"],
         "contribution": round(peer_relative_value * weights["peer_relative_value"], 3)},
        {"label": "Revenue Growth", "score": revenue_growth_trend, "weight": weights["revenue_growth_trend"],
         "contribution": round(revenue_growth_trend * weights["revenue_growth_trend"], 3)},
        {"label": "Sector Macro", "score": macro_score, "weight": weights["macro_signal"],
         "contribution": round(macro_score * weights["macro_signal"], 3)},
    ]

    raw_sum = round(sum(c["contribution"] for c in contributions), 3)

    return {
        "bullets": bullets,
        "contributions": contributions,
        "raw_composite_before_completeness_penalty": raw_sum,
        "data_completeness": data_completeness,
        "final_composite_score": composite_score,
        "profile_used": profile_name,
        "weights_used": weights,
    }
