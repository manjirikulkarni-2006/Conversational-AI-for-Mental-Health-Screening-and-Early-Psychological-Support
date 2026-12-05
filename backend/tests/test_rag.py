from pathlib import Path

from app.core.config import get_settings
from app.services.rag_service import (
    RAGService,
    chunk_text,
    extract_and_clean_text,
    load_knowledge_documents,
)


def test_document_loading_cleaning_and_chunking():
    docs = load_knowledge_documents()
    assert len(docs) >= 10
    titles = {d.title for d in docs}
    assert any("Cognitive Behavioral Therapy" in t for t in titles)
    assert any("Sleep Hygiene" in t for t in titles)

    sample = "---\ntitle: Sample\n---\n\nParagraph one.\n\n\nParagraph two."
    cleaned = extract_and_clean_text(sample)
    assert "title:" not in cleaned
    assert cleaned == "Paragraph one.\n\nParagraph two."

    chunks = chunk_text("A " * 200 + "\n\n" + "B " * 200, chunk_size=300, chunk_overlap=50)
    assert len(chunks) >= 2


def test_rag_ingest_deduplication_and_semantic_retrieval(tmp_path, monkeypatch):
    # Use isolated temporary ChromaDB directory for unit test
    settings = get_settings()
    monkeypatch.setattr(settings, "CHROMA_PERSIST_DIR", str(tmp_path / "chroma_test"))
    monkeypatch.setattr(settings, "CHROMA_COLLECTION_NAME", "test_mindcare_kb")

    service = RAGService()
    docs = load_knowledge_documents()

    first = service.ingest_documents(documents=docs)
    assert first["documents_found"] >= 10
    assert first["documents_ingested"] == first["documents_found"]
    assert first["chunks_added"] > 0

    # Second run skips unchanged documents (no duplicate ingestion)
    second = service.ingest_documents(documents=docs)
    assert second["documents_ingested"] == 0
    assert second["documents_skipped"] == first["documents_found"]
    assert second["total_chunks"] == first["total_chunks"]

    # Semantic retrieval returns relevant sources with metadata
    results = service.retrieve("How do I calm down using box breathing or grounding?")
    assert len(results) >= 1
    assert any(
        "breathing" in r.category or "mindfulness" in r.category or "anxiety" in r.category
        for r in results
    )
    formatted_sources = service.format_sources_for_response(results)
    assert len(formatted_sources) >= 1
    assert "title" in formatted_sources[0]
    assert "source" in formatted_sources[0]
