import hashlib
import logging
import os
import re
import sys
import types
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from app.core.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class KnowledgeDocument:
    doc_id: str
    title: str
    category: str
    source: str
    file_path: str
    content: str
    content_hash: str


@dataclass
class RetrievedChunk:
    chunk_id: str
    text: str
    title: str
    category: str
    source: str
    relevance_score: float
    chunk_index: int


def extract_and_clean_text(raw_text: str) -> str:
    """Clean and normalize markdown/plain text while preserving paragraph structure."""
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    # Remove YAML-style header block if present
    if text.startswith("---\n"):
        parts = text.split("\n---\n", 1)
        if len(parts) == 2:
            text = parts[1]
    # Normalize excessive blank lines and trailing spaces
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def parse_document_metadata(raw_text: str, file_path: Path) -> Dict[str, str]:
    """Parse metadata header fields from a knowledge document."""
    meta = {
        "title": file_path.stem.replace("_", " ").title(),
        "category": file_path.parent.name if file_path.parent.name != "knowledge_base" else "general",
        "source": "MindCare Curated Well-Being Reference",
    }
    if raw_text.startswith("---\n"):
        parts = raw_text.split("\n---\n", 1)
        if len(parts) == 2:
            header_lines = parts[0].splitlines()[1:]
            for line in header_lines:
                if ":" in line:
                    key, val = line.split(":", 1)
                    k = key.strip().lower()
                    v = val.strip().strip('"').strip("'")
                    if k in meta and v:
                        meta[k] = v
    return meta


def load_knowledge_documents(knowledge_dir: Optional[Path] = None) -> List[KnowledgeDocument]:
    """Load and preprocess all .md and .txt documents from the knowledge base directory."""
    settings = get_settings()
    base_dir = Path(knowledge_dir) if knowledge_dir else Path(settings.KNOWLEDGE_BASE_DIR)
    if not base_dir.exists():
        logger.warning("Knowledge base directory does not exist: %s", base_dir)
        return []

    documents: List[KnowledgeDocument] = []
    for file_path in sorted(base_dir.rglob("*")):
        if not file_path.is_file() or file_path.suffix.lower() not in {".md", ".txt"}:
            continue
        raw_text = file_path.read_text(encoding="utf-8")
        meta = parse_document_metadata(raw_text, file_path)
        cleaned = extract_and_clean_text(raw_text)
        if not cleaned:
            continue
        rel_path = file_path.relative_to(base_dir).as_posix()
        content_hash = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()
        doc_id = hashlib.md5(rel_path.encode("utf-8")).hexdigest()
        documents.append(
            KnowledgeDocument(
                doc_id=doc_id,
                title=meta["title"],
                category=meta["category"],
                source=meta["source"],
                file_path=rel_path,
                content=cleaned,
                content_hash=content_hash,
            )
        )
    return documents


def chunk_text(text: str, chunk_size: int = 550, chunk_overlap: int = 100) -> List[str]:
    """
    Split text into overlapping semantic chunks by paragraph and sentence boundaries.
    """
    if not text:
        return []

    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: List[str] = []
    current = ""

    for para in paragraphs:
        if len(para) > chunk_size:
            # Split long paragraph by sentences
            sentences = re.split(r"(?<=[.!?])\s+", para)
            for sent in sentences:
                if len(current) + len(sent) + 1 <= chunk_size:
                    current = f"{current} {sent}".strip()
                else:
                    if current:
                        chunks.append(current)
                    current = sent
            continue

        candidate = f"{current}\n\n{para}".strip() if current else para
        if len(candidate) <= chunk_size:
            current = candidate
        else:
            if current:
                chunks.append(current)
            if chunk_overlap > 0 and current:
                overlap_tail = current[-chunk_overlap:].strip()
                current = f"{overlap_tail}\n\n{para}".strip()
                if len(current) > chunk_size + chunk_overlap:
                    current = para
            else:
                current = para

    if current:
        chunks.append(current)

    return chunks


class OnnxSentenceEmbedder:
    """
    ONNX Runtime Sentence-Transformer embedder for environments where PyTorch DLLs
    are blocked by OS policy. Uses mean pooling + L2 normalization identical to SentenceTransformer.
    """

    def __init__(self, model_name: str):
        import onnxruntime as ort
        from huggingface_hub import hf_hub_download
        from tokenizers import Tokenizer

        repo_id = model_name if "/" in model_name else f"sentence-transformers/{model_name}"
        tok_path = hf_hub_download(repo_id=repo_id, filename="tokenizer.json")
        onnx_path = hf_hub_download(repo_id=repo_id, filename="onnx/model.onnx")

        self.tokenizer = Tokenizer.from_file(tok_path)
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
        self.session = ort.InferenceSession(onnx_path, providers=["CPUExecutionProvider"])
        self.input_names = {inp.name for inp in self.session.get_inputs()}

    def encode(self, texts: List[str], normalize_embeddings: bool = True) -> np.ndarray:
        encodings = self.tokenizer.encode_batch(texts)
        input_ids = np.array([e.ids for e in encodings], dtype=np.int64)
        attention_mask = np.array([e.attention_mask for e in encodings], dtype=np.int64)
        feed: Dict[str, np.ndarray] = {
            "input_ids": input_ids,
            "attention_mask": attention_mask,
        }
        if "token_type_ids" in self.input_names:
            feed["token_type_ids"] = np.array([e.type_ids for e in encodings], dtype=np.int64)

        outputs = self.session.run(None, feed)
        token_embeddings = outputs[0]  # (batch, seq_len, hidden_dim)
        mask_expanded = np.expand_dims(attention_mask, axis=-1).astype(np.float32)
        summed = np.sum(token_embeddings * mask_expanded, axis=1)
        counts = np.clip(np.sum(mask_expanded, axis=1), a_min=1e-9, a_max=None)
        pooled = summed / counts

        if normalize_embeddings:
            norms = np.linalg.norm(pooled, axis=1, keepdims=True)
            pooled = pooled / np.clip(norms, a_min=1e-12, a_max=None)
        return pooled


def _import_chromadb():
    """
    Import chromadb with telemetry disabled. If Windows Application Control blocks
    the unused opentelemetry gRPC C-extension (cygrpc), provide a no-op stub for
    that optional telemetry exporter so local PersistentClient still runs natively.
    """
    os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")
    try:
        import chromadb

        return chromadb
    except ImportError as exc:
        if "cygrpc" not in str(exc) and "Application Control" not in str(exc):
            raise
        mod_name = "opentelemetry.exporter.otlp.proto.grpc.trace_exporter"
        if mod_name not in sys.modules:
            stub = types.ModuleType(mod_name)

            class _NoOpOTLPSpanExporter:
                def __init__(self, *args, **kwargs):
                    pass

                def export(self, *args, **kwargs):
                    return None

                def shutdown(self, *args, **kwargs):
                    return None

            stub.OTLPSpanExporter = _NoOpOTLPSpanExporter
            sys.modules[mod_name] = stub
        import chromadb

        return chromadb


class RAGService:
    """ChromaDB + SentenceTransformers semantic retrieval service."""

    def __init__(self):
        self._embedder = None
        self._client = None
        self._collection = None
        self._init_error: Optional[str] = None

    def _get_embedder(self):
        if self._embedder is not None:
            return self._embedder
        settings = get_settings()
        try:
            from sentence_transformers import SentenceTransformer

            self._embedder = SentenceTransformer(settings.EMBEDDING_MODEL)
            return self._embedder
        except Exception as torch_exc:
            logger.info(
                "Falling back to ONNX Runtime Sentence-Transformer embedder (%s): %s",
                settings.EMBEDDING_MODEL,
                torch_exc,
            )
            try:
                self._embedder = OnnxSentenceEmbedder(settings.EMBEDDING_MODEL)
                return self._embedder
            except Exception as onnx_exc:
                self._init_error = f"Embedding model load error: {onnx_exc}"
                logger.error(self._init_error)
                raise

    def _get_collection(self):
        if self._collection is not None:
            return self._collection
        settings = get_settings()
        try:
            chromadb = _import_chromadb()

            persist_path = Path(settings.CHROMA_PERSIST_DIR)
            persist_path.mkdir(parents=True, exist_ok=True)
            self._client = chromadb.PersistentClient(path=str(persist_path))
            self._collection = self._client.get_or_create_collection(
                name=settings.CHROMA_COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"},
            )
            return self._collection
        except Exception as exc:
            self._init_error = f"ChromaDB initialization error: {exc}"
            logger.error(self._init_error)
            raise

    def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        embedder = self._get_embedder()
        vectors = embedder.encode(texts, normalize_embeddings=True)
        return [vec.tolist() for vec in vectors]

    def ingest_documents(
        self,
        documents: Optional[List[KnowledgeDocument]] = None,
        rebuild: bool = False,
        chunk_size: int = 550,
        chunk_overlap: int = 100,
    ) -> Dict[str, Any]:
        """
        Ingest curated documents into persistent ChromaDB storage without duplicate ingestion.
        """
        settings = get_settings()
        docs = documents if documents is not None else load_knowledge_documents()
        if not docs:
            return {
                "documents_found": 0,
                "documents_ingested": 0,
                "documents_skipped": 0,
                "chunks_added": 0,
                "total_chunks": 0,
            }

        if rebuild:
            chromadb = _import_chromadb()

            persist_path = Path(settings.CHROMA_PERSIST_DIR)
            persist_path.mkdir(parents=True, exist_ok=True)
            client = chromadb.PersistentClient(path=str(persist_path))
            try:
                client.delete_collection(name=settings.CHROMA_COLLECTION_NAME)
            except Exception:
                pass
            self._client = client
            self._collection = client.get_or_create_collection(
                name=settings.CHROMA_COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"},
            )

        collection = self._get_collection()
        existing = collection.get(include=["metadatas"])
        existing_hashes: Dict[str, str] = {}
        existing_ids_by_doc: Dict[str, List[str]] = {}
        for cid, meta in zip(existing.get("ids", []), existing.get("metadatas", [])):
            if not meta:
                continue
            d_id = meta.get("doc_id")
            c_hash = meta.get("content_hash")
            if d_id:
                existing_ids_by_doc.setdefault(d_id, []).append(cid)
                if c_hash:
                    existing_hashes[d_id] = c_hash

        docs_ingested = 0
        docs_skipped = 0
        chunks_added = 0

        for doc in docs:
            if not rebuild and existing_hashes.get(doc.doc_id) == doc.content_hash:
                docs_skipped += 1
                continue

            # Remove stale chunks for updated document
            stale_ids = existing_ids_by_doc.get(doc.doc_id, [])
            if stale_ids:
                collection.delete(ids=stale_ids)

            chunks = chunk_text(doc.content, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
            if not chunks:
                continue

            embeddings = self.generate_embeddings(chunks)
            chunk_ids = [f"{doc.doc_id}_chunk_{idx}" for idx in range(len(chunks))]
            metadatas = [
                {
                    "doc_id": doc.doc_id,
                    "title": doc.title,
                    "category": doc.category,
                    "source": doc.source,
                    "file_path": doc.file_path,
                    "content_hash": doc.content_hash,
                    "chunk_index": idx,
                }
                for idx in range(len(chunks))
            ]

            collection.add(
                ids=chunk_ids,
                documents=chunks,
                embeddings=embeddings,
                metadatas=metadatas,
            )
            docs_ingested += 1
            chunks_added += len(chunks)

        return {
            "documents_found": len(docs),
            "documents_ingested": docs_ingested,
            "documents_skipped": docs_skipped,
            "chunks_added": chunks_added,
            "total_chunks": collection.count(),
        }

    def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        min_relevance: Optional[float] = None,
    ) -> List[RetrievedChunk]:
        """Perform semantic vector similarity search in ChromaDB."""
        cleaned_query = (query or "").strip()
        if not cleaned_query:
            return []

        settings = get_settings()
        k = top_k or settings.RAG_TOP_K
        threshold = min_relevance if min_relevance is not None else settings.RAG_MIN_RELEVANCE_SCORE

        try:
            collection = self._get_collection()
            total_count = collection.count()
            if total_count == 0:
                return []

            query_embedding = self.generate_embeddings([cleaned_query])[0]
            results = collection.query(
                query_embeddings=[query_embedding],
                n_results=min(k, total_count),
                include=["documents", "metadatas", "distances"],
            )
        except Exception as exc:
            logger.warning("RAG retrieval error: %s", exc)
            return []

        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]
        ids = results.get("ids", [[]])[0]

        retrieved: List[RetrievedChunk] = []
        for cid, text, meta, dist in zip(ids, docs, metas, distances):
            # Chroma cosine distance in [0, 2]; similarity = 1 - distance
            similarity = max(0.0, min(1.0, 1.0 - float(dist)))
            if similarity < threshold:
                continue
            retrieved.append(
                RetrievedChunk(
                    chunk_id=cid,
                    text=text,
                    title=str((meta or {}).get("title", "Mental Well-Being Reference")),
                    category=str((meta or {}).get("category", "general")),
                    source=str((meta or {}).get("source", "MindCare Knowledge Base")),
                    relevance_score=round(similarity, 4),
                    chunk_index=int((meta or {}).get("chunk_index", 0)),
                )
            )
        return retrieved

    @staticmethod
    def format_context_for_prompt(chunks: List[RetrievedChunk]) -> str:
        """Format retrieved chunks into grounded prompt context with source labels."""
        if not chunks:
            return ""
        blocks = []
        for idx, ch in enumerate(chunks, start=1):
            blocks.append(
                f"[Source {idx}: {ch.title} | Category: {ch.category} | Origin: {ch.source}]\n{ch.text}"
            )
        return "\n\n---\n\n".join(blocks)

    @staticmethod
    def format_sources_for_response(chunks: List[RetrievedChunk]) -> List[Dict[str, Any]]:
        """Deduplicate retrieved chunks by title for clean frontend source display."""
        seen_titles = set()
        sources: List[Dict[str, Any]] = []
        for ch in chunks:
            if ch.title in seen_titles:
                continue
            seen_titles.add(ch.title)
            excerpt = ch.text[:220].strip() + ("..." if len(ch.text) > 220 else "")
            sources.append(
                {
                    "title": ch.title,
                    "category": ch.category,
                    "source": ch.source,
                    "excerpt": excerpt,
                    "relevance_score": ch.relevance_score,
                }
            )
        return sources

    def status(self) -> Dict[str, Any]:
        try:
            collection = self._get_collection()
            return {"available": True, "total_chunks": collection.count(), "error": None}
        except Exception as exc:
            return {"available": False, "total_chunks": 0, "error": str(exc)}


rag_service = RAGService()
