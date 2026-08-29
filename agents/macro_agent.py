"""
Macro/government-policy agent.

Retrieves relevant policy documents for a sector (RAG over the corpus
ingested by ingest_policy_docs.py) and asks the LLM to produce a
STRUCTURED, GROUNDED signal - never a free-floating opinion from the
model's general knowledge. If no relevant documents are retrieved,
this returns "neutral" rather than letting the LLM guess - same
guardrail philosophy as your clinical agent's pre-LLM filtering.
"""

import os
from pathlib import Path
from datetime import date

from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain_chroma import Chroma
from langchain_core.prompts import ChatPromptTemplate

from models.macro import MacroSignal

CHROMA_DIR = Path(__file__).parent.parent / ".chroma_db"
COLLECTION_NAME = "sector_policy_docs"

SYSTEM_PROMPT = """You are a macro/policy analyst assessing how government policy affects a specific sector.

You will be given retrieved excerpts from government policy documents (budget announcements, \
ministry reports, PIB releases). Base your assessment ONLY on the provided excerpts - do not use \
outside knowledge or speculate beyond what's stated in the documents.

If the excerpts don't contain enough relevant information to form a view, say so explicitly and \
default to "neutral" rather than guessing.

Respond in this exact format:
SIGNAL: <strong_tailwind|mild_tailwind|neutral|mild_headwind|strong_headwind>
REASONING: <2-3 sentences, grounded in the specific excerpts provided>
"""


def get_macro_signal(sector: str, k: int = 5) -> MacroSignal:
    embeddings = OpenAIEmbeddings(model="text-embedding-3-small")

    if not CHROMA_DIR.exists():
        return _neutral_fallback(sector, "No policy corpus has been ingested yet")

    vectorstore = Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=str(CHROMA_DIR),
    )

    results = vectorstore.similarity_search(
        query=f"government policy, budget allocation, or regulatory support for the {sector} sector in India",
        k=k,
        filter={"sector": sector},
    )

    if not results:
        return _neutral_fallback(sector, f"No policy documents found for sector '{sector}' in the corpus")

    excerpts_text = "\n\n---\n\n".join(
        f"[Source: {r.metadata.get('source_file', 'unknown')}]\n{r.page_content}" for r in results
    )
    source_files = list({r.metadata.get("source_file", "unknown") for r in results})

    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        ("user", f"Sector: {sector}\n\nRetrieved excerpts:\n\n{excerpts_text}"),
    ])

    response = llm.invoke(prompt.format_messages())
    parsed = _parse_response(response.content)

    return MacroSignal(
        sector=sector,
        signal=parsed["signal"],
        reasoning=parsed["reasoning"],
        supporting_sources=source_files,
        as_of_date=date.today(),
    )


def _parse_response(text: str) -> dict:
    """Parse the LLM's structured text output. Falls back to neutral if parsing fails -
    never let a malformed LLM response crash the pipeline."""
    lines = text.strip().split("\n")
    signal = "neutral"
    reasoning = text.strip()

    for line in lines:
        if line.upper().startswith("SIGNAL:"):
            candidate = line.split(":", 1)[1].strip().lower()
            if candidate in ("strong_tailwind", "mild_tailwind", "neutral", "mild_headwind", "strong_headwind"):
                signal = candidate
        if line.upper().startswith("REASONING:"):
            reasoning = line.split(":", 1)[1].strip()

    return {"signal": signal, "reasoning": reasoning}


def _neutral_fallback(sector: str, reason: str) -> MacroSignal:
    return MacroSignal(
        sector=sector,
        signal="neutral",
        reasoning=f"Defaulted to neutral: {reason}.",
        supporting_sources=[],
        as_of_date=date.today(),
    )
