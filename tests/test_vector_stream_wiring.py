"""The Qdrant and Redis connections, without either server."""
from unittest.mock import MagicMock

import pytest

import core.stream as stream
from backend.vector.qdrant_client import QdrantVectorStore, SearchQuery


def test_qdrant_store_search_works_with_the_installed_client():
    qdrant = pytest.importorskip("qdrant_client")
    from qdrant_client.models import Distance, PointStruct, VectorParams

    store = object.__new__(QdrantVectorStore)
    store._client = qdrant.QdrantClient(":memory:")
    store._client.create_collection(
        "products", vectors_config=VectorParams(size=3, distance=Distance.COSINE))
    store._client.upsert("products", points=[
        PointStruct(id=1, vector=[1.0, 0.0, 0.0], payload={"name": "near"}),
        PointStruct(id=2, vector=[0.0, 1.0, 0.0], payload={"name": "far"}),
    ])

    hits = store.search(SearchQuery(collection="products", vector=[1.0, 0.0, 0.0], top_k=1))

    assert [(h.record_id, h.payload, h.collection) for h in hits] == [("1", {"name": "near"}, "products")]


def test_redis_url_selects_the_server(monkeypatch):
    fake = MagicMock()
    monkeypatch.setattr(stream, "redis", fake)
    monkeypatch.setenv("REDIS_URL", "redis://cache.internal:6380/2")
    stream._client()
    fake.Redis.from_url.assert_called_once_with("redis://cache.internal:6380/2", decode_responses=True)


def test_published_events_are_capped(monkeypatch):
    server = MagicMock()
    monkeypatch.setattr(stream, "_r", server)
    stream.publish({"type": "tick"})
    assert server.xadd.call_args.kwargs == {"maxlen": stream.STREAM_MAXLEN, "approximate": True}
