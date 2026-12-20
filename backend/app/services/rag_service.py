"""RAG pipeline: page-aware chunking, embeddings, local vector index, and cosine retrieval."""

import json
import math
import re
from typing import Dict, List, Optional, Tuple
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.entities import DocumentChunk, UploadedDocument
from app.services.ai_service import AIService

settings = get_settings()


def chunk_pages(pages: List[Dict], chunk_size: int = 900, overlap: int = 180) -> List[Dict]:
    """Split extracted pages into overlapping semantic chunks preserving page references."""
    chunks: List[Dict] = []
    chunk_idx = 0
    for page in pages:
        page_num = page["page_number"]
        text = re.sub(r"\s+", " ", (page.get("text") or "").strip())
        if not text:
            continue
        start = 0
        length = len(text)
        while start < length:
            end = min(start + chunk_size, length)
            if end < length:
                # Prefer snapping to a sentence or space boundary
                snap = text.rfind(". ", start + int(chunk_size * 0.6), end)
                if snap == -1:
                    snap = text.rfind(" ", start + int(chunk_size * 0.6), end)
                if snap > start:
                    end = snap + 1
            piece = text[start:end].strip()
            if piece:
                chunks.append(
                    {
                        "chunk_index": chunk_idx,
                        "page_number": page_num,
                        "content": piece,
                        "token_count": len(piece.split()),
                    }
                )
                chunk_idx += 1
            if end >= length:
                break
            start = max(end - overlap, start + 1)
    return chunks


def _cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    if a.shape != b.shape or a.size == 0:
        return 0.0
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0:
        return 0.0
    return float(np.dot(a, b) / denom)


class RAGService:
    def __init__(self, ai_service: Optional[AIService] = None):
        self.ai = ai_service or AIService()

    def index_document(self, db: Session, doc: UploadedDocument, pages: List[Dict]) -> Tuple[int, str]:
        """Chunk document, generate embeddings (cloud if configured, else local TF-IDF), and persist."""
        raw_chunks = chunk_pages(pages, settings.CHUNK_SIZE, settings.CHUNK_OVERLAP)
        db.query(DocumentChunk).filter(DocumentChunk.document_id == doc.id).delete()

        if not raw_chunks:
            doc.chunk_count = 0
            doc.embedding_provider = "none"
            db.commit()
            return 0, "none"

        texts = [c["content"] for c in raw_chunks]
        embeddings: Optional[List[List[float]]] = None
        emb_provider = "tfidf-local"

        if self.ai.openai.is_configured():
            embeddings = self.ai.openai.embed_texts(texts)
            if embeddings and len(embeddings) == len(texts):
                emb_provider = f"openai:{settings.OPENAI_EMBEDDING_MODEL}"

        if embeddings is None and self.ai.gemini.is_configured():
            embeddings = self.ai.gemini.embed_texts(texts)
            if embeddings and len(embeddings) == len(texts):
                emb_provider = f"gemini:{settings.GEMINI_EMBEDDING_MODEL}"

        # Always save local TF-IDF index snapshot to disk for fast offline semantic search
        self._save_local_index(doc.id, raw_chunks)

        for idx, c in enumerate(raw_chunks):
            emb_json = json.dumps(embeddings[idx]) if embeddings else None
            db.add(
                DocumentChunk(
                    document_id=doc.id,
                    chunk_index=c["chunk_index"],
                    page_number=c["page_number"],
                    content=c["content"],
                    embedding_json=emb_json,
                    token_count=c["token_count"],
                )
            )

        doc.chunk_count = len(raw_chunks)
        doc.embedding_provider = emb_provider
        db.commit()
        return len(raw_chunks), emb_provider

    def retrieve(
        self,
        db: Session,
        doc: UploadedDocument,
        query: str,
        top_k: Optional[int] = None,
    ) -> Tuple[str, List[Dict]]:
        """Retrieve top-k relevant document chunks using vector cosine similarity."""
        k = top_k or settings.RAG_TOP_K
        chunks = (
            db.query(DocumentChunk)
            .filter(DocumentChunk.document_id == doc.id)
            .order_by(DocumentChunk.chunk_index)
            .all()
        )
        if not chunks:
            return "", []

        scores: List[Tuple[float, DocumentChunk]] = []

        # Attempt dense cloud embedding retrieval if chunks were embedded with OpenAI/Gemini
        if doc.embedding_provider.startswith("openai:") and chunks[0].embedding_json and self.ai.openai.is_configured():
            q_embs = self.ai.openai.embed_texts([query])
            if q_embs:
                q_vec = q_embs[0]
                for ch in chunks:
                    if ch.embedding_json:
                        scores.append((_cosine_similarity(q_vec, json.loads(ch.embedding_json)), ch))
        elif doc.embedding_provider.startswith("gemini:") and chunks[0].embedding_json and self.ai.gemini.is_configured():
            q_embs = self.ai.gemini.embed_texts([query])
            if q_embs:
                q_vec = q_embs[0]
                for ch in chunks:
                    if ch.embedding_json:
                        scores.append((_cosine_similarity(q_vec, json.loads(ch.embedding_json)), ch))

        # Local TF-IDF cosine vector retrieval (reliable, zero-cost, offline capable)
        if not scores:
            corpus = [c.content for c in chunks]
            vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=4096)
            try:
                matrix = vectorizer.fit_transform(corpus + [query])
                doc_vecs = matrix[:-1]
                q_vec = matrix[-1]
                sims = (doc_vecs @ q_vec.T).toarray().ravel()
                for idx, ch in enumerate(chunks):
                    val = float(sims[idx])
                    if math.isnan(val):
                        val = 0.0
                    scores.append((val, ch))
            except ValueError:
                scores = [(0.1, ch) for ch in chunks]

        # Blend slight keyword overlap boost for exact academic terms
        q_terms = {t for t in re.findall(r"[a-zA-Z0-9]{3,}", query.lower())}
        reranked = []
        for sim, ch in scores:
            c_lower = ch.content.lower()
            overlap = sum(1 for t in q_terms if t in c_lower) / max(len(q_terms), 1)
            combined = min(1.0, sim * 0.8 + overlap * 0.25)
            reranked.append((combined, ch))

        reranked.sort(key=lambda x: x[0], reverse=True)
        selected = reranked[:k]

        refs: List[Dict] = []
        context_parts: List[str] = []
        for score, ch in selected:
            snippet = ch.content[:280].strip() + ("..." if len(ch.content) > 280 else "")
            refs.append(
                {
                    "document_id": doc.id,
                    "filename": doc.original_filename,
                    "page_number": ch.page_number,
                    "chunk_index": ch.chunk_index,
                    "score": round(float(score), 3),
                    "snippet": snippet,
                }
            )
            context_parts.append(f"[Source: {doc.original_filename}, Page {ch.page_number}]\n{ch.content}")

        return "\n\n".join(context_parts), refs

    def _save_local_index(self, doc_id: int, chunks: List[Dict]) -> None:
        idx_path = settings.upload_path / "vector_index" / f"doc_{doc_id}.json"
        idx_path.write_text(json.dumps(chunks, ensure_ascii=False), encoding="utf-8")

    def delete_local_index(self, doc_id: int) -> None:
        idx_path = settings.upload_path / "vector_index" / f"doc_{doc_id}.json"
        if idx_path.exists():
            idx_path.unlink()
