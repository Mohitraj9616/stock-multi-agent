"""
Quick debug: print every field yfinance actually returns for one ticker,
so we can see exactly what's populated vs. None for NSE stocks.

Usage:
    python debug_yfinance_fields.py RELIANCE.NS
"""

import sys
import yfinance as yf

ticker = sys.argv[1] if len(sys.argv) > 1 else "RELIANCE.NS"
info = yf.Ticker(ticker).info

fields_of_interest = [
    "trailingEps", "trailingPE", "revenueGrowth", "profitMargins",
    "returnOnEquity", "returnOnAssets", "marketCap",
]

print(f"Fields of interest for {ticker}:\n")
for f in fields_of_interest:
    print(f"  {f}: {info.get(f, '<<key not present at all>>')}")

print(f"\nTotal keys available in info dict: {len(info)}")
print("\nAll keys containing 'equity', 'return', or 'roe' (case-insensitive):")
for k in info.keys():
    if any(term in k.lower() for term in ["equity", "return", "roe"]):
        print(f"  {k}: {info[k]}")
