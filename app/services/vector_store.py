import time
import uuid
from dataclasses import dataclass

from qdrant_client import QdrantClient
from qdrant_client.http import models

from app.core.config import get_settings
from app.services.chunker import TextChunk
from app.services.embeddings import EmbeddingClient


@dataclass(frozen=True)
class RetrievedChunk:
    text: str
    score: float
    page_start: int
    page_end: int
    chunk_index: int

    def as_trace_payload(self) -> dict:
        return {
            "score": round(self.score, 4),
            "page_start": self.page_start,
            "page_end": self.page_end,
            "chunk_index": self.chunk_index,
            "text": self.text[:1200],
        }


class VectorStore:
    def __init__(self, embeddings: EmbeddingClient | None = None) -> None:
        self.settings = get_settings()
        self.embeddings = embeddings or EmbeddingClient()
        self.client = QdrantClient(url=self.settings.qdrant_url, timeout=20)

    def wait_until_ready(self, max_attempts: int = 30, delay_seconds: float = 2.0) -> None:
        last_error: Exception | None = None
        for _ in range(max_attempts):
            try:
                self.client.get_collections()
                return
            except Exception as exc:  # pragma: no cover - depends on container startup timing
                last_error = exc
                time.sleep(delay_seconds)
        raise RuntimeError(f"Qdrant did not become ready: {last_error}")

    def ensure_collection(self) -> None:
        collections = self.client.get_collections().collections
        if any(collection.name == self.settings.qdrant_collection for collection in collections):
            info = self.client.get_collection(self.settings.qdrant_collection)
            vector_config = info.config.params.vectors
            existing_size = getattr(vector_config, "size", None)
            if existing_size and existing_size != self.embeddings.dimensions:
                raise RuntimeError(
                    "Qdrant collection vector size does not match the configured embedding provider. "
                    "Set a new QDRANT_COLLECTION or clear the qdrant_data Docker volume."
                )
            return
        self.client.create_collection(
            collection_name=self.settings.qdrant_collection,
            vectors_config=models.VectorParams(
                size=self.embeddings.dimensions,
                distance=models.Distance.COSINE,
            ),
        )

    def upsert_chunks(self, document_id: str, filename: str, chunks: list[TextChunk]) -> None:
        if not chunks:
            return
        vectors = self.embeddings.embed_texts([chunk.text for chunk in chunks])
        points = []
        for chunk, vector in zip(chunks, vectors, strict=True):
            points.append(
                models.PointStruct(
                    id=str(uuid.uuid4()),
                    vector=vector,
                    payload={
                        "document_id": document_id,
                        "filename": filename,
                        "chunk_index": chunk.chunk_index,
                        "page_start": chunk.page_start,
                        "page_end": chunk.page_end,
                        "text": chunk.text,
                    },
                )
            )
        self.client.upsert(collection_name=self.settings.qdrant_collection, points=points)

    def retrieve(self, document_id: str, query: str, limit: int) -> list[RetrievedChunk]:
        vector = self.embeddings.embed_text(query)
        query_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="document_id",
                    match=models.MatchValue(value=document_id),
                )
            ]
        )
        hits = self.client.search(
            collection_name=self.settings.qdrant_collection,
            query_vector=vector,
            query_filter=query_filter,
            limit=limit,
            with_payload=True,
        )
        results: list[RetrievedChunk] = []
        for hit in hits:
            payload = hit.payload or {}
            results.append(
                RetrievedChunk(
                    text=str(payload.get("text", "")),
                    score=float(hit.score),
                    page_start=int(payload.get("page_start") or 0),
                    page_end=int(payload.get("page_end") or 0),
                    chunk_index=int(payload.get("chunk_index") or 0),
                )
            )
        return results
