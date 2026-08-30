"""
Node functions for the fundamentals + macro pipeline graph.

Each node takes the current PipelineState, does one job, and returns
the fields it updated (LangGraph merges this into state). Keeping
nodes single-purpose mirrors the task-per-node discipline in your
Airflow DAGs - easier to test, retry, and reason about in isolation.
"""

import logging
from config.loader import get_sector_tickers, get_scoring_weights
from data.fetch_fundamentals import fetch_sector_fundamentals
from data.peer_comparison import compute_peer_comparison
from data.scoring import (
    score_fundamentals,
    score_peer_relative_value,
    score_revenue_growth,
    apply_completeness_penalty,
)
from data.shortlisting import apply_shortlist
from agents.macro_agent import get_macro_signal
from models.fundamentals import FundamentalMetrics
from graphs.state import PipelineState, ScoredStock

logger = logging.getLogger(__name__)


def load_tickers_node(state: PipelineState) -> dict:
    """Resolve the sector key into its configured ticker list."""
    tickers = get_sector_tickers(state["sector"])
    return {"tickers": tickers}


def fetch_fundamentals_node(state: PipelineState) -> dict:
    """Fetch fundamentals for every ticker in the sector. Partial failures don't stop the batch."""
    results = fetch_sector_fundamentals(state["sector"], state["tickers"])
    ok = sum(1 for r in results if isinstance(r, FundamentalMetrics))
    logger.info(f"Fetched fundamentals: {ok}/{len(results)} succeeded")
    return {"fundamentals_results": results}


def fetch_macro_node(state: PipelineState) -> dict:
    """Fetch the sector-level macro/policy signal once - it applies to every stock in the sector."""
    signal = get_macro_signal(state["sector"])
    return {"macro_signal": signal}


def score_node(state: PipelineState) -> dict:
    """
    Combine fundamental + peer + macro signals into a composite score
    per stock, using the sector's scoring_profile weights from
    sectors.yaml, then apply a data-completeness penalty. Fully
    deterministic - no LLM call in this node.
    """
    scoring_config = get_scoring_weights(state["sector"])
    weights = scoring_config["weights"]
    logger.info(f"Using scoring profile '{scoring_config['profile_used']}' for sector '{state['sector']}'")

    macro_score = state["macro_signal"].to_numeric() if state.get("macro_signal") else 0.0

    scored: list[ScoredStock] = []
    successes = [r for r in state["fundamentals_results"] if isinstance(r, FundamentalMetrics)]

    for metrics in successes:
        peer_comparison = compute_peer_comparison(metrics, state["fundamentals_results"])

        fundamental_score = score_fundamentals(metrics)
        peer_relative_value = score_peer_relative_value(peer_comparison)
        revenue_growth_trend = score_revenue_growth(metrics)

        raw_composite = (
            fundamental_score * weights["fundamental_score"]
            + peer_relative_value * weights["peer_relative_value"]
            + macro_score * weights["macro_signal"]
            + revenue_growth_trend * weights["revenue_growth_trend"]
        )

        composite, completeness = apply_completeness_penalty(raw_composite, metrics)

        scored.append(ScoredStock(
            ticker=metrics.ticker,
            company_name=metrics.company_name,
            fundamental_score=fundamental_score,
            peer_relative_value=peer_relative_value,
            revenue_growth_trend=revenue_growth_trend,
            macro_score=macro_score,
            data_completeness=completeness,
            composite_score=composite,
            shortlisted=False,  # resolved below by apply_shortlist, per the sector's configured mode
            metrics=metrics,
            peer_comparison=peer_comparison,
        ))

    scored.sort(key=lambda s: s["composite_score"], reverse=True)
    scored = apply_shortlist(scored, scoring_config["shortlist"], scoring_config["shortlist_threshold"])
    shortlist = [s for s in scored if s["shortlisted"]]

    return {"scored_stocks": scored, "shortlist": shortlist}
