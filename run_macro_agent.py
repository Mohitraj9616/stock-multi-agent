"""
Test the macro agent against a single sector, without touching
fundamentals or running the full graph yet.

Usage:
    python run_macro_agent.py --sector energy
"""

import argparse
from dotenv import load_dotenv

load_dotenv()  # picks up OPENAI_API_KEY from .env

from agents.macro_agent import get_macro_signal


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sector", required=True, help="Sector key, e.g. energy, it_services")
    args = parser.parse_args()

    print(f"Fetching macro signal for sector: {args.sector}\n")
    signal = get_macro_signal(args.sector)

    print(f"Signal: {signal.signal}")
    print(f"Reasoning: {signal.reasoning}")
    print(f"Sources: {signal.supporting_sources}")
    print(f"Numeric score (0-1): {signal.to_numeric()}")


if __name__ == "__main__":
    main()
