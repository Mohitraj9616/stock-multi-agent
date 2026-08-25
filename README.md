# Stock Multi-Agent System — Phase 1: Fundamentals + Macro Engine

## Setup

```bash
pip install -r requirements.txt
```

## Run the fundamentals fetcher (data layer, no LLM yet)

```bash
python run_fundamentals.py                    # all sectors
python run_fundamentals.py --sector it_services   # single sector
```

This validates that real data is flowing correctly before any agent logic
touches it — fetch → validate → compare against peers, all deterministic,
no LLM involved yet.

## Project structure

```
stock_agent/
├── config/
│   ├── sectors.yaml       # sector -> ticker universe + scoring weights (edit this to add sectors)
│   └── loader.py          # config loading utilities
├── models/
│   └── fundamentals.py    # Pydantic schemas — the contract every module talks through
├── data/
│   ├── fetch_fundamentals.py   # yfinance-backed fetcher (swap this file to change data source)
│   └── peer_comparison.py      # deterministic peer/sector comparison math
├── agents/                # (next: LangGraph agents go here)
└── run_fundamentals.py    # entry point for phase 1 data validation
```

## Design principles

- **All numbers come from deterministic code, never from an LLM.** Agents added
  later will interpret these numbers, not compute them — avoids hallucinated
  financial figures.
- **Sector/ticker universe is config-driven** (`sectors.yaml`), not hardcoded —
  add a new sector by editing YAML, not Python.
- **Data source is isolated behind `fetch_fundamentals.py`.** Swapping yfinance
  for Kite Connect or a paid vendor later means writing one new fetcher file
  that returns the same `FundamentalMetrics` shape — nothing else changes.
- **Partial failures don't kill a batch.** A bad/delisted ticker returns a
  typed `FundamentalFetchError`, not an exception — mirrors the dead-letter-queue
  pattern instead of failing the whole pipeline over one bad record.

## Next steps

1. Run this against real data, sanity-check the numbers for a few known stocks
2. Add the macro/government-policy RAG agent (separate corpus, separate module)
3. Build the LangGraph state machine wiring fundamental + macro + scoring together
4. Add the technical analysis agent (entry/exit points)
