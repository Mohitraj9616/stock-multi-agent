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
    parser.add_argument("--no-technical", action="store_true",
                         help="Skip technical analysis (fundamentals + macro + scoring only, faster/cheaper)")
    args = parser.parse_args()

    print(f"Running pipeline for sector: {args.sector}\n")
    result = run_pipeline(args.sector, include_technical=not args.no_technical)

    macro = result["macro_signal"]
    print(f"Macro signal: {macro.signal}  (score: {macro.to_numeric()})")
    print(f"Macro reasoning: {macro.reasoning}\n")

    print(f"{'Ticker':<15}{'Company':<32}{'Fund.':<7}{'Peer':<7}{'RevGr':<7}{'Macro':<7}{'Data%':<7}{'Composite':<10}{'Shortlisted'}")
    print("-" * 105)
    for s in result["scored_stocks"]:
        print(f"{s['ticker']:<15}{s['company_name'][:30]:<32}"
              f"{s['fundamental_score']:<7}{s['peer_relative_value']:<7}{s['revenue_growth_trend']:<7}"
              f"{s['macro_score']:<7}{s['data_completeness']:<7}{s['composite_score']:<10}{'YES' if s['shortlisted'] else ''}")

    print(f"\n{len(result['shortlist'])} stock(s) shortlisted out of {len(result['scored_stocks'])} analyzed.")

    technical_results = result.get("technical_results", [])
    if technical_results:
        print(f"\n{'='*100}\nTECHNICAL ANALYSIS — ENTRY/EXIT SIGNALS\n{'='*100}")
        for tr in technical_results:
            snap = tr["snapshot"]
            ee = tr["entry_exit"]
            assessment = tr["assessment"]

            print(f"\n{tr['ticker']}")
            print(f"  Signal: {assessment.signal}  |  Confluence: {', '.join(assessment.confluence_factors) or 'none noted'}")
            print(f"  Reasoning: {assessment.reasoning}")
            print(f"  RSI: {snap.rsi_14}  |  MACD hist: {snap.macd_histogram}  |  "
                  f"SMA50: {snap.sma_50}  |  SMA200: {snap.sma_200}")

            if ee:
                print(f"  Current: ₹{ee.current_price}  →  Entry: ₹{ee.entry_price}  →  "
                      f"Target: ₹{ee.target_price}  |  Stop-loss: ₹{ee.stop_loss_price}")
                print(f"  Expected growth: {ee.expected_growth_pct}%  |  Risk:Reward: 1:{ee.risk_reward_ratio}  |  "
                      f"Suggested timeframe: {ee.suggested_timeframe}")
            else:
                print("  No valid entry/exit range (support/resistance too tight or unavailable)")
    elif result["shortlist"]:
        print("\n[!] Stocks were shortlisted but no technical results were produced - "
              "check price history availability for these tickers.")


if __name__ == "__main__":
    main()
