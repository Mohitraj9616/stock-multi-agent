"""
Runs the fundamentals + macro + scoring pipeline (technical analysis
skipped - not needed for the dashboard yet) across every configured
sector, and saves the results to a JSON file.

The dashboard reads THIS FILE, not the live pipeline - so opening the
dashboard doesn't re-run fundamentals fetches or burn OpenAI API calls
on the macro agent every time you look at it. Re-run this script
whenever you want fresh data (e.g. once a day, or before a session).

Usage:
    python export_dashboard_data.py
    python export_dashboard_data.py --sector energy   # just one sector
"""

import argparse
import json
import datetime
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

from config.loader import get_all_sectors, get_scoring_weights
from graphs.pipeline import run_pipeline
from data.explainability import generate_explanation

OUTPUT_DIR = Path(__file__).parent / "dashboard_data"
OUTPUT_PATH = OUTPUT_DIR / "latest.json"


def serialize_scored_stock(stock: dict, weights: dict, profile_name: str, macro_signal_obj) -> dict:
    """Flatten a ScoredStock (which holds nested Pydantic models) into
    plain JSON-serializable data, including a full explanation of the score."""
    metrics = stock["metrics"]
    peer = stock["peer_comparison"]

    explanation = generate_explanation(
        ticker=stock["ticker"],
        fundamental_score=stock["fundamental_score"],
        peer_relative_value=stock["peer_relative_value"],
        revenue_growth_trend=stock["revenue_growth_trend"],
        macro_score=stock["macro_score"],
        composite_score=stock["composite_score"],
        data_completeness=stock["data_completeness"],
        weights=weights,
        profile_name=profile_name,
        eps=metrics.eps,
        pe_ratio=metrics.pe_ratio,
        sector_avg_pe=peer.sector_avg_pe,
        pe_vs_sector_ratio=peer.pe_vs_sector_ratio,
        revenue_growth_yoy=metrics.revenue_growth_yoy,
        net_profit_margin=metrics.net_profit_margin,
        macro_signal=macro_signal_obj.signal if macro_signal_obj else None,
        macro_reasoning=macro_signal_obj.reasoning if macro_signal_obj else None,
    )

    return {
        "ticker": stock["ticker"],
        "company_name": stock["company_name"],
        "fundamental_score": stock["fundamental_score"],
        "peer_relative_value": stock["peer_relative_value"],
        "revenue_growth_trend": stock["revenue_growth_trend"],
        "macro_score": stock["macro_score"],
        "data_completeness": stock["data_completeness"],
        "composite_score": stock["composite_score"],
        "shortlisted": stock["shortlisted"],
        "metrics": metrics.model_dump(mode="json"),
        "peer_comparison": peer.model_dump(mode="json"),
        "explanation": explanation,
    }


def export_sector(sector_key: str, display_name: str) -> dict:
    print(f"  Running pipeline for {sector_key}...")
    result = run_pipeline(sector_key, include_technical=False)

    macro = result.get("macro_signal")
    scoring_config = get_scoring_weights(sector_key)
    weights = scoring_config["weights"]
    profile_name = scoring_config["profile_used"]

    return {
        "sector_key": sector_key,
        "display_name": display_name,
        "macro_signal": macro.model_dump(mode="json") if macro else None,
        "scoring_profile": profile_name,
        "scoring_weights": weights,
        "stocks": [serialize_scored_stock(s, weights, profile_name, macro) for s in result["scored_stocks"]],
        "shortlist_count": len(result.get("shortlist", [])),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sector", help="Export just one sector instead of all configured sectors")
    args = parser.parse_args()

    all_sectors = get_all_sectors()
    sectors_to_run = {args.sector: all_sectors[args.sector]} if args.sector else all_sectors

    output = {
        "generated_at": datetime.datetime.now().isoformat(),
        "sectors": {},
    }

    print(f"Exporting dashboard data for {len(sectors_to_run)} sector(s)...\n")
    for sector_key, sector_info in sectors_to_run.items():
        output["sectors"][sector_key] = export_sector(sector_key, sector_info["display_name"])

    OUTPUT_DIR.mkdir(exist_ok=True)
    with open(OUTPUT_PATH, "w") as f:
        json.dump(output, f, indent=2)

    print(f"\nSaved dashboard data -> {OUTPUT_PATH}")
    print("Run the dashboard with: streamlit run dashboard/app.py")


if __name__ == "__main__":
    main()
