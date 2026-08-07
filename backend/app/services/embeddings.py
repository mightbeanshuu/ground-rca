"""Embedding providers.

Two providers share one interface so the retrieval layer never learns which one is
active:

* ``hash`` is a dependency-free feature-hash embedder. It is deterministic, needs no
  network and is the default so tests and the public serverless demo keep working with
  zero credentials. It is a *baseline*, not a claim of semantic quality.
* ``openai`` calls a real embedding model.

Every persisted vector records the ``model_id`` and dimension that produced it. Vectors
written by one model are never compared against another model's query vector: the
retriever degrades to lexical-only instead, because a silent cross-model cosine score is
a fabricated number and this project scores fabricated numbers as zero.
"""

from __future__ import annotations

import math
import os
import re
from abc import ABC, abstractmethod
from hashlib import sha256

TOKEN_PATTERN = re.compile(r"[a-zA-Z0-9_.:-]+")


def tokenize(text: str) -> list[str]:
    return [token.lower() for token in TOKEN_PATTERN.findall(text)]


def normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0.0:
        return vector
    return [value / norm for value in vector]


class EmbeddingProvider(ABC):
    """Contract every embedding backend must satisfy."""

    model_id: str
    dimensions: int

    @abstractmethod
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed corpus text. Returns unit-norm vectors in input order."""

    @abstractmethod
    def embed_query(self, text: str) -> list[float]:
        """Embed a single query. Returns a unit-norm vector."""


class HashEmbeddingProvider(EmbeddingProvider):
    """Deterministic signed feature-hash over unigrams and bigrams.

    This is the v0.1 baseline preserved verbatim so the locked evaluation can prove that
    a provider-backed model actually beats it rather than merely replacing it.
    """

    def __init__(self, dimensions: int = 256) -> None:
        self.dimensions = dimensions
        self.model_id = f"hash-signed-bigram-{dimensions}"

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        tokens = tokenize(text)
        features = tokens + [
            f"{left}::{right}" for left, right in zip(tokens, tokens[1:], strict=False)
        ]
        for feature in features:
            digest = sha256(feature.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimensions
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += sign
        return normalize(vector)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


class OpenAIEmbeddingProvider(EmbeddingProvider):
    """Provider-backed embeddings via the OpenAI embeddings API.

    The client is constructed lazily so importing this module never requires the optional
    dependency or a credential.
    """

    DIMENSIONS_BY_MODEL = {
        "text-embedding-3-small": 1536,
        "text-embedding-3-large": 3072,
    }

    def __init__(self, model: str = "text-embedding-3-small", api_key: str | None = None) -> None:
        self.model_id = model
        self.dimensions = self.DIMENSIONS_BY_MODEL.get(model, 1536)
        self._api_key = api_key or os.environ.get("OPENAI_API_KEY")
        self._client = None

    def _ensure_client(self):
        if self._client is not None:
            return self._client
        if not self._api_key:
            raise RuntimeError(
                "GROUND_RCA_EMBEDDING_PROVIDER=openai requires OPENAI_API_KEY. "
                "Unset the provider to use the offline hash baseline."
            )
        try:
            from openai import OpenAI
        except ImportError as error:  # pragma: no cover - depends on optional extra
            raise RuntimeError(
                "The openai package is not installed. Run: uv sync --extra openai"
            ) from error
        self._client = OpenAI(api_key=self._api_key)
        return self._client

    def _call(self, texts: list[str]) -> list[list[float]]:
        client = self._ensure_client()
        vectors: list[list[float]] = []
        # The API caps batch size; 128 keeps requests well inside the token limit.
        for start in range(0, len(texts), 128):
            batch = texts[start : start + 128]
            response = client.embeddings.create(model=self.model_id, input=batch)
            ordered = sorted(response.data, key=lambda item: item.index)
            vectors.extend(normalize(list(item.embedding)) for item in ordered)
        return vectors

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        return self._call(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._call([text])[0]


def build_embedding_provider(provider: str, model: str | None = None) -> EmbeddingProvider:
    """Resolve the configured provider name to an instance."""
    normalized = (provider or "hash").strip().lower()
    if normalized == "hash":
        return HashEmbeddingProvider()
    if normalized == "openai":
        return OpenAIEmbeddingProvider(model=model or "text-embedding-3-small")
    raise ValueError(f"unknown embedding provider: {provider!r} (expected 'hash' or 'openai')")
