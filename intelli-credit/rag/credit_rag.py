"""
rag/credit_rag.py
Lightweight, offline-capable RAG retriever for CredIntel.

Indexes Indian credit policy guidelines (RBI Five Cs, GST reconciliation,
circular-trading red flags) and optional borrower text documents into
overlapping chunks using TF-IDF cosine similarity (scikit-learn).

Zero external API keys required — runs locally, in Streamlit Cloud, and in CI.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Sequence

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

DEFAULT_KB_DIR = Path(__file__).resolve().parent.parent / "data" / "knowledge_base"


@dataclass(frozen=True)
class DocumentChunk:
    """Single indexed chunk from a policy document or borrower filing."""

    chunk_id: str
    source: str
    text: str


@dataclass(frozen=True)
class RetrievalResult:
    """Ranked retrieval hit returned by CreditPolicyRAG.retrieve()."""

    chunk_id: str
    source: str
    score: float
    text: str

    def to_dict(self) -> dict[str, object]:
        return {
            "chunk_id": self.chunk_id,
            "source": self.source,
            "score": round(float(self.score), 4),
            "text": self.text,
        }


def chunk_text(
    text: str,
    source: str,
    chunk_size: int = 600,
    chunk_overlap: int = 120,
) -> List[DocumentChunk]:
    """Split text into overlapping character windows respecting paragraph boundaries."""
    cleaned = text.strip()
    if not cleaned:
        return []

    paragraphs = [p.strip() for p in cleaned.split("\n\n") if p.strip()]
    chunks: List[DocumentChunk] = []
    buffer = ""
    idx = 0

    for para in paragraphs:
        candidate = f"{buffer}\n\n{para}".strip() if buffer else para
        if len(candidate) <= chunk_size:
            buffer = candidate
            continue

        if buffer:
            chunks.append(DocumentChunk(chunk_id=f"{source}::chunk_{idx}", source=source, text=buffer))
            idx += 1
            overlap_tail = buffer[-chunk_overlap:].strip() if chunk_overlap > 0 else ""
            buffer = f"{overlap_tail}\n\n{para}".strip() if overlap_tail else para
        else:
            # Single paragraph longer than chunk_size: hard-slice with overlap.
            start = 0
            step = max(1, chunk_size - chunk_overlap)
            while start < len(para):
                piece = para[start : start + chunk_size].strip()
                if piece:
                    chunks.append(
                        DocumentChunk(chunk_id=f"{source}::chunk_{idx}", source=source, text=piece)
                    )
                    idx += 1
                start += step
            buffer = ""

    if buffer:
        chunks.append(DocumentChunk(chunk_id=f"{source}::chunk_{idx}", source=source, text=buffer))

    return chunks


class CreditPolicyRAG:
    """In-memory TF-IDF cosine-similarity retriever over credit policy and borrower docs."""

    def __init__(
        self,
        kb_dir: Optional[os.PathLike[str] | str] = None,
        chunk_size: int = 600,
        chunk_overlap: int = 120,
        auto_load: bool = True,
    ) -> None:
        self.kb_dir: Path = Path(kb_dir) if kb_dir is not None else DEFAULT_KB_DIR
        self.chunk_size: int = chunk_size
        self.chunk_overlap: int = chunk_overlap
        self._chunks: List[DocumentChunk] = []
        self._vectorizer: Optional[TfidfVectorizer] = None
        self._matrix = None

        if auto_load and self.kb_dir.exists():
            self.index_directory(self.kb_dir)

    @property
    def num_chunks(self) -> int:
        return len(self._chunks)

    def _rebuild_index(self) -> None:
        if not self._chunks:
            self._vectorizer = None
            self._matrix = None
            return
        self._vectorizer = TfidfVectorizer(
            stop_words="english",
            ngram_range=(1, 2),
            sublinear_tf=True,
        )
        self._matrix = self._vectorizer.fit_transform([c.text for c in self._chunks])

    def index_directory(
        self,
        directory: os.PathLike[str] | str,
        extensions: Sequence[str] = (".md", ".txt"),
    ) -> int:
        """Load and index all supported text/markdown files in a directory."""
        dir_path = Path(directory)
        if not dir_path.exists():
            raise FileNotFoundError(f"Knowledge base directory not found: {dir_path}")

        added = 0
        for file_path in sorted(dir_path.iterdir()):
            if file_path.is_file() and file_path.suffix.lower() in extensions:
                text = file_path.read_text(encoding="utf-8")
                new_chunks = chunk_text(
                    text=text,
                    source=file_path.name,
                    chunk_size=self.chunk_size,
                    chunk_overlap=self.chunk_overlap,
                )
                self._chunks.extend(new_chunks)
                added += len(new_chunks)

        self._rebuild_index()
        return added

    def add_text(self, text: str, source: str = "uploaded_document") -> int:
        """Dynamically ingest raw text (e.g., an uploaded borrower filing) into the index."""
        new_chunks = chunk_text(
            text=text,
            source=source,
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
        )
        if not new_chunks:
            return 0
        self._chunks.extend(new_chunks)
        self._rebuild_index()
        return len(new_chunks)

    def retrieve(
        self,
        query: str,
        top_k: int = 3,
        min_score: float = 0.0,
    ) -> List[RetrievalResult]:
        """Return top-k ranked chunks matching the query by cosine similarity."""
        cleaned_query = (query or "").strip()
        if not cleaned_query or top_k <= 0 or not self._chunks or self._vectorizer is None:
            return []

        query_vec = self._vectorizer.transform([cleaned_query])
        sims = cosine_similarity(query_vec, self._matrix).flatten()
        ranked_indices = np.argsort(sims)[::-1][:top_k]

        results: List[RetrievalResult] = []
        for idx in ranked_indices:
            score = float(sims[idx])
            if score <= min_score:
                continue
            chunk = self._chunks[int(idx)]
            results.append(
                RetrievalResult(
                    chunk_id=chunk.chunk_id,
                    source=chunk.source,
                    score=score,
                    text=chunk.text,
                )
            )
        return results
