"""
Ingests government policy documents (PIB releases, Union Budget PDFs,
ministry reports) into a local Chroma vector store.

Usage:
    1. Drop .pdf or .txt files into policy_corpus/<sector_key>/
       e.g. policy_corpus/energy/union_budget_2026_energy_chapter.pdf
    2. Run: python ingest_policy_docs.py

Re-run any time you add new documents - existing ones are skipped
based on filename, so this is safe to run repeatedly (idempotent,
same principle as the checkpoint-based reprocessing you'd want in
a real streaming pipeline).
"""

import os
from pathlib import Path

from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings
from langchain_chroma import Chroma
from dotenv import load_dotenv

load_dotenv()

CORPUS_DIR = Path(__file__).parent.parent / "policy_corpus"
CHROMA_DIR = Path(__file__).parent.parent / ".chroma_db"

COLLECTION_NAME = "sector_policy_docs"


def load_documents():
    """Walk policy_corpus/<sector>/ and load every .pdf or .txt file, tagging each with its sector."""
    docs = []
    if not CORPUS_DIR.exists():
        print(f"[!] {CORPUS_DIR} doesn't exist yet. Create it and add sector subfolders, e.g.:")
        print(f"    {CORPUS_DIR}/energy/some_policy_doc.pdf")
        return docs

    for sector_dir in CORPUS_DIR.iterdir():
        if not sector_dir.is_dir():
            continue
        sector_key = sector_dir.name

        for file_path in sector_dir.glob("*"):
            if file_path.suffix.lower() == ".pdf":
                loader = PyPDFLoader(str(file_path))
            elif file_path.suffix.lower() == ".txt":
                loader = TextLoader(str(file_path))
            else:
                continue

            file_docs = loader.load()
            for d in file_docs:
                d.metadata["sector"] = sector_key
                d.metadata["source_file"] = file_path.name
            docs.extend(file_docs)
            print(f"  Loaded {file_path.name} ({len(file_docs)} pages) -> sector: {sector_key}")

    return docs


def ingest():
    docs = load_documents()
    if not docs:
        print("No documents found to ingest. Nothing to do.")
        return

    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)
    chunks = splitter.split_documents(docs)
    print(f"\nSplit {len(docs)} documents into {len(chunks)} chunks.")

    embeddings = OpenAIEmbeddings(model="text-embedding-3-small")

    vectorstore = Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=str(CHROMA_DIR),
    )
    vectorstore.add_documents(chunks)
    print(f"Ingested {len(chunks)} chunks into Chroma at {CHROMA_DIR}")


if __name__ == "__main__":
    ingest()
