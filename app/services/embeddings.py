import threading
from typing import Any

from app.core.config import get_settings


_FASTEMBED_MODELS: dict[tuple[str, str, int], Any] = {}
_FASTEMBED_LOCK = threading.Lock()


class EmbeddingClient:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.provider = self.settings.embedding_provider.lower()
        if self.provider not in {"fastembed", "local"}:
            raise RuntimeError(
                f"Unsupported embedding provider '{self.settings.embedding_provider}'. "
                "This project is configured for local FastEmbed embeddings; set EMBEDDING_PROVIDER=fastembed."
            )
        self.model_name = self.settings.fastembed_model

    @property
    def dimensions(self) -> int:
        try:
            from fastembed import TextEmbedding

            return int(TextEmbedding.get_embedding_size(self.model_name))
        except Exception:
            return self.settings.embedding_dimensions

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        model = self._model()
        vectors = model.passage_embed(texts, batch_size=self.settings.fastembed_batch_size)
        return [_vector_to_list(vector) for vector in vectors]

    def embed_text(self, text: str) -> list[float]:
        model = self._model()
        vectors = model.query_embed(text, batch_size=1)
        return _vector_to_list(next(iter(vectors)))

    def _model(self) -> Any:
        cache_dir = self.settings.model_cache_dir
        cache_key = (self.model_name, str(cache_dir.resolve()), self.settings.fastembed_threads)
        with _FASTEMBED_LOCK:
            model = _FASTEMBED_MODELS.get(cache_key)
            if model is not None:
                return model

            from fastembed import TextEmbedding

            kwargs: dict[str, Any] = {
                "model_name": self.model_name,
                "cache_dir": str(cache_dir),
            }
            if self.settings.fastembed_threads > 0:
                kwargs["threads"] = self.settings.fastembed_threads
            model = TextEmbedding(**kwargs)
            _FASTEMBED_MODELS[cache_key] = model
            return model


def _vector_to_list(vector: Any) -> list[float]:
    if hasattr(vector, "tolist"):
        values = vector.tolist()
    else:
        values = list(vector)
    return [float(value) for value in values]
