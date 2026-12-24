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
