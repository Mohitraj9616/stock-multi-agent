"""
Run the full fundamentals + macro + scoring pipeline for a sector.

Usage:
    python run_pipeline.py --sector energy
"""

import argparse
from dotenv import load_dotenv

load_dotenv()

from graphs.pipeline import run_pipeline


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sector", required=True, help="Sector key, e.g. energy, it_services")
    args = parser.parse_args()

    print(f"Running pipeline for sector: {args.sector}\n")
    result = run_pipeline(args.sector)

    macro = result["macro_signal"]
    print(f"Macro signal: {macro.signal}  (score: {macro.to_numeric()})")
    print(f"Macro reasoning: {macro.reasoning}\n")

    print(f"{'Ticker':<15}{'Company':<35}{'Fund.':<8}{'Peer':<8}{'RevGr':<8}{'Macro':<8}{'Composite':<10}{'Shortlisted'}")
    print("-" * 100)
    for s in result["scored_stocks"]:
        print(f"{s['ticker']:<15}{s['company_name'][:33]:<35}"
              f"{s['fundamental_score']:<8}{s['peer_relative_value']:<8}{s['revenue_growth_trend']:<8}"
              f"{s['macro_score']:<8}{s['composite_score']:<10}{'YES' if s['shortlisted'] else ''}")

    print(f"\n{len(result['shortlist'])} stock(s) shortlisted out of {len(result['scored_stocks'])} analyzed.")


if __name__ == "__main__":
    main()
