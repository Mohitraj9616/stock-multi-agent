"""
The pipeline graph itself: sector -> tickers -> fundamentals + macro -> score -> shortlist.

fundamentals and macro are independent of each other (macro doesn't need
per-ticker data), so they're wired as parallel branches that both feed
into scoring - LangGraph handles the fan-out/fan-in automatically.
"""

from langgraph.graph import StateGraph, START, END

from graphs.state import PipelineState
from graphs.nodes import load_tickers_node, fetch_fundamentals_node, fetch_macro_node, score_node


def build_graph():
    graph = StateGraph(PipelineState)

    graph.add_node("load_tickers", load_tickers_node)
    graph.add_node("fetch_fundamentals", fetch_fundamentals_node)
    graph.add_node("fetch_macro", fetch_macro_node)
    graph.add_node("score", score_node)

    graph.add_edge(START, "load_tickers")

    # Fan-out: both branches run after tickers are loaded
    graph.add_edge("load_tickers", "fetch_fundamentals")
    graph.add_edge("load_tickers", "fetch_macro")

    # Fan-in: score waits for both branches to complete
    graph.add_edge("fetch_fundamentals", "score")
    graph.add_edge("fetch_macro", "score")

    graph.add_edge("score", END)

    return graph.compile()


def run_pipeline(sector: str) -> PipelineState:
    app = build_graph()
    result = app.invoke({"sector": sector})
    return result
