"""
Phase 1, step 1: fetch real fundamentals for every stock in every configured
sector, and compute peer comparisons.

Run this first to validate the data layer before any agent/LLM logic touches it.

    python run_fundamentals.py
    python run_fundamentals.py --sector it_services
"""

import argparse
import json
from dataclasses import asdict

from config.loader import get_all_sectors, get_sector_tickers
from data.fetch_fundamentals import fetch_sector_fundamentals
from data.peer_comparison import compute_peer_comparison
from models.fundamentals import FundamentalMetrics, FundamentalFetchError


def run_for_sector(sector_key: str, tickers: list[str]):
    print(f"\n{'='*60}\nSECTOR: {sector_key}\n{'='*60}")
    results = fetch_sector_fundamentals(sector_key, tickers)

    successes = [r for r in results if isinstance(r, FundamentalMetrics)]
    failures = [r for r in results if isinstance(r, FundamentalFetchError)]

    for metrics in successes:
        peer_comp = compute_peer_comparison(metrics, results)
        print(f"\n{metrics.company_name} ({metrics.ticker})")
        print(f"  EPS: {metrics.eps}  |  P/E: {metrics.pe_ratio}  |  "
              f"Rev Growth YoY: {metrics.revenue_growth_yoy}%  |  Net Margin: {metrics.net_profit_margin}%")
        print(f"  Sector avg P/E: {peer_comp.sector_avg_pe}  ->  {peer_comp.relative_valuation}")

    if failures:
        print(f"\n  [!] Failed to fetch: {[f.ticker + ' (' + f.error + ')' for f in failures]}")

    return successes, failures


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sector", help="Run for a single sector key (see config/sectors.yaml)")
    args = parser.parse_args()

    if args.sector:
        tickers = get_sector_tickers(args.sector)
        run_for_sector(args.sector, tickers)
    else:
        for sector_key, sector_data in get_all_sectors().items():
            run_for_sector(sector_key, sector_data["tickers"])


if __name__ == "__main__":
    main()
