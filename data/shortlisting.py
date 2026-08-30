"""
Shortlisting: decides WHICH already-scored stocks make the cut.

Deliberately separate from scoring.py - scoring answers "how good is
this stock", shortlisting answers "given all the scores in this run,
which ones do we act on". Keeping them apart means you can change your
selection strategy (top-N vs percentile) without touching the scoring
math at all, and vice versa.
"""

from graphs.state import ScoredStock


def apply_shortlist(scored_stocks: list[ScoredStock], shortlist_config: dict, legacy_threshold: float) -> list[ScoredStock]:
    """
    Mutates and returns the list with `shortlisted` set correctly per the
    configured mode. Input is assumed already sorted descending by
    composite_score (graphs/nodes.py does this before calling in).
    """
    mode = shortlist_config.get("mode", "threshold")
    floor = shortlist_config.get("min_quality_floor", 0.0)

    if mode == "top_n":
        n = shortlist_config.get("top_n", 3)
        for i, stock in enumerate(scored_stocks):
            stock["shortlisted"] = (i < n) and (stock["composite_score"] >= floor)

    elif mode == "percentile":
        pct = shortlist_config.get("percentile", 0.7)
        cutoff = _percentile_cutoff(scored_stocks, pct)
        for stock in scored_stocks:
            stock["shortlisted"] = (stock["composite_score"] >= cutoff) and (stock["composite_score"] >= floor)

    else:  # legacy fixed threshold
        for stock in scored_stocks:
            stock["shortlisted"] = stock["composite_score"] >= legacy_threshold

    return scored_stocks


def _percentile_cutoff(scored_stocks: list[ScoredStock], percentile: float) -> float:
    """
    Score at the given percentile of THIS run's own distribution.
    percentile=0.7 means "top 30%" - i.e. the cutoff below which 70% of
    stocks fall. Simple nearest-rank method - fine for small universes
    (a handful of stocks per sector); revisit if sector sizes grow large
    enough that interpolation would matter.
    """
    if not scored_stocks:
        return 0.0
    scores = sorted((s["composite_score"] for s in scored_stocks), reverse=True)
    idx = max(0, min(len(scores) - 1, int(len(scores) * (1 - percentile))))
    return scores[idx]
