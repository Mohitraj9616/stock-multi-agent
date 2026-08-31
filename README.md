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

## Macro / Government Policy Agent (RAG)

1. Copy `.env.example` to `.env` and add your `OPENAI_API_KEY`
2. Drop policy PDFs/txt files into `policy_corpus/<sector_key>/` (see `policy_corpus/README.md`)
3. Ingest them into the local Chroma vector store:
   ```bash
   python data/ingest_policy_docs.py
   ```
4. Test the agent against a sector:
   ```bash
   python run_macro_agent.py --sector energy
   ```

The agent only reasons over retrieved excerpts — it never uses the LLM's general
knowledge for policy claims, and defaults to a "neutral" signal if no relevant
documents are found, rather than guessing.

## Full Pipeline (LangGraph)

Runs fundamentals + macro signal + composite scoring together, fanning out
fundamentals and macro as parallel branches that both feed into scoring:

```bash
python run_pipeline.py --sector energy
```

This prints every stock in the sector with its component scores
(fundamental, peer-relative-value, revenue-growth-trend, macro) and the
weighted composite score, and flags which stocks cross the shortlist
threshold (both configurable in `config/sectors.yaml`).

All scoring math is deterministic — no LLM call in `graphs/nodes.py`'s
`score_node`. The LLM is only used inside the macro agent, to interpret
retrieved policy excerpts — never to invent a numeric score.

## Scoring Logic (v2 — refined)

`data/scoring.py` computes four deterministic components per stock, no LLM involved:

- **fundamental_score** — EPS sign (binary) + net margin, continuous 0–1. **ROE is deliberately excluded**: `yfinance` doesn't provide `returnOnEquity`/`returnOnAssets` for NSE tickers at all (confirmed via `debug_yfinance_fields.py` — the key is entirely absent, not null). Penalizing every stock equally for a data-source gap isn't a real signal; revisit if you add a source that reliably reports NSE ROE.
- **peer_relative_value** — continuous function of P/E ÷ sector-average P/E (not bucketed — a stock 2% cheaper than peers no longer scores identically to one 40% cheaper)
- **revenue_growth_trend** — continuous, floored at -10% YoY, capped at +25% YoY (moderate vs. severe decline are now distinguishable, instead of both flattening to 0)
- **macro_score** — from the macro agent's qualitative signal

These combine into a **composite_score** using weights from a **scoring profile** — `mature` (utilities/energy: growth weighted lower), `growth` (IT/pharma: growth weighted higher), or `balanced` (default). Each sector in `sectors.yaml` declares its `scoring_profile`; add new profiles or override a sector's profile without touching code.

A **data-completeness penalty** scales the composite score down when the remaining fundamental fields (EPS, P/E, revenue growth, margin) are missing — floored at 0.3x. `data_completeness` is shown alongside the composite score in `run_pipeline.py`'s output table.

**Shortlisting** (`data/shortlisting.py`) is deliberately separate from scoring — scoring answers "how good is this stock", shortlisting answers "given this run's scores, which ones make the cut". Configured per-mode in `sectors.yaml`:

- `mode: top_n` (current default) — best N stocks in the sector by composite score
- `mode: percentile` — stocks scoring at or above a percentile of *this run's own* distribution, so the cutoff self-adjusts as scoring logic evolves instead of going stale like a fixed number
- `mode: threshold` — legacy fixed cutoff

A `min_quality_floor` applies regardless of mode — a stock is never shortlisted below this absolute score, even if it's technically top-N, so a weak sector doesn't force mediocre stocks into the shortlist just to fill slots.

**Known limitation:** `debug_yfinance_fields.py <ticker>` is a standalone diagnostic script — run it any time a metric looks suspiciously absent, to check whether `yfinance` actually supports that field for NSE before assuming it's a per-stock data problem.

## Technical Analysis Agent (entry/exit points)

Runs automatically as the final graph step, but **only on shortlisted stocks** — no point computing entry/exit levels for stocks that already failed fundamentals + macro.

- `data/technical_indicators.py` — RSI(14), MACD, SMA-50/200, Bollinger Bands, and support/resistance (recent swing low/high) computed via the `ta` library against real OHLCV data from `yfinance`. Fully deterministic.
- `data/entry_exit_calculator.py` — computes entry price, target, stop-loss, expected growth %, and risk:reward ratio from support/resistance and a fixed minimum 1.5:1 risk-reward ratio. **Pure arithmetic — the LLM never generates a price.** If price is near support, support becomes the entry (disciplined entry); otherwise current price is used (momentum entry). Target extends past resistance if resistance alone wouldn't clear the minimum risk-reward ratio.
- `agents/technical_agent.py` — the *only* place an LLM touches this data, and its job is strictly confluence interpretation (do RSI/MACD/moving averages agree with each other?) and plain-language reasoning — never a price.

`suggested_timeframe` is a rough heuristic based on the *size* of the expected move, not a timing prediction — treat it as "roughly how long this kind of move usually takes to play out," not a forecast.

```bash
python run_pipeline.py --sector energy
```

now prints entry/exit levels and technical reasoning for every shortlisted stock, underneath the fundamentals/macro table.

## Dashboard (Streamlit)

The dashboard reads from a **static exported JSON file**, not the live pipeline — so opening/refreshing it doesn't re-run fundamentals fetches or burn OpenAI API calls every time. Re-run the export whenever you want fresh numbers.

```bash
# 1. Generate/refresh the data (runs fundamentals + macro + scoring, skips
#    technical analysis - not needed for this view yet, and skipping it
#    keeps this fast and cheap)
python export_dashboard_data.py                 # all sectors
python export_dashboard_data.py --sector energy # just one

# 2. Launch the dashboard
streamlit run dashboard/app.py
```

This opens in your browser at `localhost:8501` — nothing to host, no cost beyond what you already pay for OpenAI/data calls during export.

**Views:**
- **All Sectors Overview** — every sector's top pick, shortlist count, and macro signal at a glance
- **Per-sector view** — macro signal + reasoning, composite score bar chart (shortlisted stocks highlighted green), a component-score breakdown (fundamental/peer-value/growth/macro side by side per stock), a full fundamentals table with shortlisted rows highlighted, and a **"Why These Scores?" explainability section** — an expandable panel per stock showing exactly which factors drove its score and by how much

`run_pipeline.py` also now supports `--no-technical` if you want the CLI table without waiting on/paying for the technical analysis agent.

## Explainability (`data/explainability.py`)

Every composite score has a fully traceable explanation, generated **deterministically - no extra LLM call, no added cost or hallucination risk**. Each bullet ties directly to a real computed number (e.g. "P/E is 32.6% below sector average"), and the contribution table shows the literal arithmetic: `score x weight = contribution` for each of the four components, summing to the composite score. If data was incomplete, the completeness penalty is shown explicitly rather than hidden.

The only LLM-generated text surfaced here is the macro agent's *reasoning* (quoted, not regenerated) - and that's clearly labeled as sourced from retrieved policy documents, not invented.

## Next steps

1. ~~Run fundamentals fetcher against real data~~ done
2. ~~Add the macro/government-policy RAG agent~~ done
3. ~~Build the LangGraph state machine wiring fundamental + macro + scoring together~~ done
4. ~~Add the technical analysis agent (entry/exit points)~~ done (built, currently paused)
5. ~~Build the fundamentals+macro dashboard~~ done
6. ~~Add score explainability~~ done
7. Revisit technical analysis / entry-exit refinement once shortlist quality is validated
8. Broker integration (Kite Connect / Upstox) + paper trading mode
