"""
Standalone knowledge-base document ingestion script for MindCare AI.
Usage:
    python scripts/ingest_documents.py
    python scripts/ingest_documents.py --rebuild
"""
import argparse
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.services.rag_service import load_knowledge_documents, rag_service


def main():
    parser = argparse.ArgumentParser(description="Ingest MindCare AI knowledge base into ChromaDB.")
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Delete and rebuild the ChromaDB collection from scratch.",
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=550,
        help="Maximum characters per chunk (default: 550).",
    )
    parser.add_argument(
        "--chunk-overlap",
        type=int,
        default=100,
        help="Character overlap between consecutive chunks (default: 100).",
    )
    args = parser.parse_args()

    docs = load_knowledge_documents()
    print(f"Found {len(docs)} knowledge base documents.")
    summary = rag_service.ingest_documents(
        documents=docs,
        rebuild=args.rebuild,
        chunk_size=args.chunk_size,
        chunk_overlap=args.chunk_overlap,
    )
    print("Ingestion complete:")
    for key, val in summary.items():
        print(f"  {key}: {val}")


if __name__ == "__main__":
    main()
