"""
Fundamentals + macro dashboard.

Reads dashboard_data/latest.json (produced by export_dashboard_data.py)
- does NOT call yfinance, OpenAI, or the pipeline directly. This keeps
the dashboard fast and free to open/refresh as often as you want; only
re-run export_dashboard_data.py when you want fresh numbers.

Run with:
    streamlit run dashboard/app.py
"""

import json
from pathlib import Path
from datetime import datetime

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

DATA_PATH = Path(__file__).parent.parent / "dashboard_data" / "latest.json"

st.set_page_config(page_title="Stock Multi-Agent Dashboard", layout="wide")


@st.cache_data
def load_data():
    if not DATA_PATH.exists():
        return None
    with open(DATA_PATH, "r") as f:
        return json.load(f)


def macro_badge(signal: str) -> str:
    colors = {
        "strong_tailwind": "🟢 Strong Tailwind",
        "mild_tailwind": "🟢 Mild Tailwind",
        "neutral": "⚪ Neutral",
        "mild_headwind": "🟠 Mild Headwind",
        "strong_headwind": "🔴 Strong Headwind",
    }
    return colors.get(signal, signal)


def render_sector_view(sector_data: dict):
    macro = sector_data.get("macro_signal")
    stocks = sector_data["stocks"]

    if not stocks:
        st.warning("No stocks with data for this sector.")
        return

    df = pd.DataFrame(stocks)
    df["pe_ratio"] = df["metrics"].apply(lambda m: m.get("pe_ratio"))
    df["eps"] = df["metrics"].apply(lambda m: m.get("eps"))
    df["revenue_growth_yoy"] = df["metrics"].apply(lambda m: m.get("revenue_growth_yoy"))
    df["net_profit_margin"] = df["metrics"].apply(lambda m: m.get("net_profit_margin"))
    df["market_cap"] = df["metrics"].apply(lambda m: m.get("market_cap"))
    df["sector_avg_pe"] = df["peer_comparison"].apply(lambda p: p.get("sector_avg_pe"))
    df["relative_valuation"] = df["peer_comparison"].apply(lambda p: p.get("relative_valuation"))

    df = df.sort_values("composite_score", ascending=False)

    # ---- Top row: macro signal + summary metrics ----
    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        if macro:
            st.markdown(f"### Macro Signal: {macro_badge(macro['signal'])}")
            st.caption(macro["reasoning"])
            if macro.get("supporting_sources"):
                st.caption(f"Sources: {', '.join(macro['supporting_sources'])}")
    with col2:
        st.metric("Stocks Analyzed", len(df))
    with col3:
        st.metric("Shortlisted", int(df["shortlisted"].sum()))

    st.divider()

    # ---- Composite score bar chart, shortlisted highlighted ----
    st.subheader("Composite Scores")
    fig = px.bar(
        df, x="ticker", y="composite_score", color="shortlisted",
        color_discrete_map={True: "#2ecc71", False: "#95a5a6"},
        labels={"composite_score": "Composite Score", "ticker": "", "shortlisted": "Shortlisted"},
        text="composite_score",
    )
    fig.update_traces(texttemplate="%{text:.3f}", textposition="outside")
    fig.update_layout(showlegend=True, yaxis_range=[0, 1.05])
    st.plotly_chart(fig, use_container_width=True)

    # ---- Component score breakdown ----
    st.subheader("Score Components")
    component_cols = ["fundamental_score", "peer_relative_value", "revenue_growth_trend", "macro_score"]
    melted = df.melt(id_vars="ticker", value_vars=component_cols, var_name="component", value_name="score")
    fig2 = px.bar(
        melted, x="ticker", y="score", color="component", barmode="group",
        labels={"score": "Score (0-1)", "ticker": "", "component": "Component"},
    )
    st.plotly_chart(fig2, use_container_width=True)

    # ---- Fundamentals table ----
    st.subheader("Fundamentals")
    display_df = df[[
        "ticker", "company_name", "eps", "pe_ratio", "sector_avg_pe",
        "relative_valuation", "revenue_growth_yoy", "net_profit_margin",
        "composite_score", "shortlisted",
    ]].copy()
    display_df.columns = [
        "Ticker", "Company", "EPS", "P/E", "Sector Avg P/E",
        "Valuation", "Rev Growth YoY %", "Net Margin %",
        "Composite Score", "Shortlisted",
    ]
    st.dataframe(
        display_df.style.apply(
            lambda row: ["background-color: #d4f7dc" if row["Shortlisted"] else "" for _ in row],
            axis=1,
        ),
        use_container_width=True,
        hide_index=True,
    )

    # ---- Explainability: why did each stock score the way it did? ----
    st.subheader("Why These Scores? — Full Breakdown")
    st.caption(
        "Every number below is computed directly from real data - no step here is generated "
        "or guessed by an LLM. The macro signal's reasoning IS LLM-generated, but only from "
        "retrieved policy documents (see the Macro Signal section above for sourcing)."
    )

    for _, row in df.iterrows():
        explanation = row.get("explanation")
        if not explanation:
            continue

        label = f"{'✅ ' if row['shortlisted'] else ''}{row['ticker']} — composite {row['composite_score']}"
        with st.expander(label):
            for bullet in explanation["bullets"]:
                st.markdown(f"- {bullet}")

            st.markdown(f"**Scoring profile used:** `{explanation['profile_used']}`")

            contrib_df = pd.DataFrame(explanation["contributions"])
            contrib_df.columns = ["Component", "Score (0-1)", "Weight", "Contribution to Composite"]
            st.dataframe(contrib_df, use_container_width=True, hide_index=True)

            raw = explanation["raw_composite_before_completeness_penalty"]
            completeness = explanation["data_completeness"]
            final = explanation["final_composite_score"]
            if completeness < 1.0:
                st.caption(
                    f"Raw weighted sum: {raw} → scaled by data completeness ({int(completeness*100)}%) "
                    f"→ final composite: {final}"
                )
            else:
                st.caption(f"Weighted sum = final composite: {final} (all required data was available, no penalty applied)")


def render_overview(data: dict):
    st.subheader("All Sectors Overview")

    rows = []
    for sector_key, sector_data in data["sectors"].items():
        stocks = sector_data["stocks"]
        if not stocks:
            continue
        best = max(stocks, key=lambda s: s["composite_score"])
        macro = sector_data.get("macro_signal")
        rows.append({
            "Sector": sector_data["display_name"],
            "Stocks Analyzed": len(stocks),
            "Shortlisted": sector_data["shortlist_count"],
            "Top Pick": f"{best['ticker']} ({best['composite_score']:.3f})",
            "Macro Signal": macro_badge(macro["signal"]) if macro else "—",
        })

    overview_df = pd.DataFrame(rows)
    st.dataframe(overview_df, use_container_width=True, hide_index=True)

    # Best stock per sector, compared
    st.subheader("Top Pick per Sector")
    best_rows = []
    for sector_key, sector_data in data["sectors"].items():
        if not sector_data["stocks"]:
            continue
        best = max(sector_data["stocks"], key=lambda s: s["composite_score"])
        best_rows.append({
            "sector": sector_data["display_name"],
            "ticker": best["ticker"],
            "composite_score": best["composite_score"],
        })
    if best_rows:
        best_df = pd.DataFrame(best_rows)
        fig = px.bar(
            best_df, x="sector", y="composite_score", text="ticker",
            labels={"composite_score": "Composite Score", "sector": ""},
        )
        fig.update_traces(textposition="outside")
        fig.update_layout(yaxis_range=[0, 1.05])
        st.plotly_chart(fig, use_container_width=True)


def main():
    st.title("📊 Stock Multi-Agent Dashboard")

    data = load_data()
    if data is None:
        st.error(
            f"No data found at `{DATA_PATH}`. Run `python export_dashboard_data.py` first."
        )
        return

    generated_at = datetime.fromisoformat(data["generated_at"])
    st.caption(f"Data generated: {generated_at.strftime('%d %b %Y, %I:%M %p')}")

    sector_options = {"__overview__": "📋 All Sectors (Overview)"}
    for key, sector_data in data["sectors"].items():
        sector_options[key] = sector_data["display_name"]

    selected = st.sidebar.selectbox(
        "Sector",
        options=list(sector_options.keys()),
        format_func=lambda k: sector_options[k],
    )

    st.sidebar.divider()
    st.sidebar.caption(
        "Data is static - reflects the last time `export_dashboard_data.py` was run. "
        "Re-run that script to refresh, then reload this page."
    )

    if selected == "__overview__":
        render_overview(data)
    else:
        st.header(sector_options[selected])
        render_sector_view(data["sectors"][selected])


if __name__ == "__main__":
    main()
