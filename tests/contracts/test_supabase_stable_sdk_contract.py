"""Exercise the reviewed stable SDK against in-process HTTP responses only."""
from dataclasses import replace
import json

import httpx
import pytest

from backend.contracts.events import Event
from backend.events.adapters.supabase import SupabaseEventRepository
from backend.events.repository import EventIdentityConflict


def test_stable_sdk_uses_ignore_duplicates_and_exact_readback():
    from supabase import ClientOptions, create_client

    original = Event("synthetic-event", "synthetic-workspace", "order", "order-test",
                     "payment_observed", 1, 1.0, source="fixture", payload={"amount": 5})
    rows = {}
    methods = []

    def handler(request):
        assert request.url.host == "example.invalid"
        assert request.url.path == "/rest/v1/canonical_events"
        methods.append(request.method)
        if request.method == "POST":
            assert request.url.params["on_conflict"] == "event_id"
            assert set(request.headers["Prefer"].split(",")) >= {
                "return=representation", "resolution=ignore-duplicates",
            }
            row = json.loads(request.content)
            if row["event_id"] in rows:
                return httpx.Response(201, json=[])
            rows[row["event_id"]] = row
            return httpx.Response(201, json=[row])
        assert request.method == "GET"
        assert request.url.params["event_id"] == f"eq.{original.event_id}"
        return httpx.Response(200, json=[rows[original.event_id]])

    with httpx.Client(transport=httpx.MockTransport(handler), trust_env=False) as http_client:
        client = create_client("https://example.invalid", "synthetic-key", options=ClientOptions(
            httpx_client=http_client, auto_refresh_token=False, persist_session=False))
        assert SupabaseEventRepository(client=client).append(original).appended
        assert SupabaseEventRepository(client=client).append(original).idempotent
        with pytest.raises(EventIdentityConflict):
            SupabaseEventRepository(client=client).append(replace(original, payload={"amount": 6}))
    assert rows == {original.event_id: original.to_dict()}
    assert methods == ["POST", "POST", "GET", "POST", "GET"]


def test_stable_sdk_paginated_stream_and_tail_respect_count_and_server_cap():
    from supabase import ClientOptions, create_client

    source = [
        Event(f"event-{i}", "synthetic-workspace", "order", "order-test",
              "payment_observed", 1, float(i // 2), source="fixture")
        for i in range(6)
    ]
    requests = []

    def handler(request):
        assert request.method == "GET"
        assert request.url.host == "example.invalid"
        assert request.url.path == "/rest/v1/canonical_events"
        assert "count=exact" in request.headers["Prefer"]
        params = request.url.params
        descending = params["order"] == "occurred_at.desc,event_id.desc"
        assert params["order"] in ("occurred_at.asc,event_id.asc", "occurred_at.desc,event_id.desc")
        if "event_type" in params:
            assert params["event_type"] == "eq.payment_observed"
        if "aggregate_id" in params:
            assert params["aggregate_id"] == "eq.order-test"
        offset, size = int(params["offset"]), int(params["limit"])
        requests.append((offset, size, descending))
        ordered = list(reversed(source)) if descending else source
        # Simulate a lower server-side max-rows cap than the requested range.
        page = ordered[offset:offset + min(size, 2)]
        content_range = f"{offset}-{offset + len(page) - 1}/{len(source)}" if page else f"*/{len(source)}"
        return httpx.Response(206, json=[event.to_dict() for event in page],
                              headers={"Content-Range": content_range})

    with httpx.Client(transport=httpx.MockTransport(handler), trust_env=False) as http_client:
        client = create_client("https://example.invalid", "synthetic-key", options=ClientOptions(
            httpx_client=http_client, auto_refresh_token=False, persist_session=False))
        repository = SupabaseEventRepository(client=client)
        assert list(repository.stream()) == source
        assert [offset for offset, _, _ in requests] == [0, 2, 4]
        requests.clear()
        assert list(repository.stream(event_type="payment_observed", aggregate_id="order-test", limit=3)) == source[:3]
        assert requests == [(0, 3, False), (2, 1, False)]
        requests.clear()
        assert repository.tail(3, event_type="payment_observed") == source[-3:]
        assert requests == [(0, 3, True), (2, 1, True)]
        requests.clear()
        assert repository.tail(0) == [] and list(repository.stream(limit=0)) == []
        assert requests == []
