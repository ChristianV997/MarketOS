"""A live dropship launch never builds a paid campaign around placeholder videos."""
from __future__ import annotations

from backend.integrations import tiktok_ads
from backend.launch import orchestrator


def _spy(monkeypatch, *, ads):
    calls: list[str] = []
    monkeypatch.setattr(tiktok_ads, "_DRY_RUN", False)
    monkeypatch.setattr(tiktok_ads, "create_campaign", lambda **_k: calls.append("campaign") or "c1")
    monkeypatch.setattr(tiktok_ads, "create_ad_group", lambda *_a, **_k: "g1")
    monkeypatch.setattr(tiktok_ads, "create_ads_batch", lambda *_a, **_k: list(ads))
    monkeypatch.setattr(tiktok_ads, "pause_campaign", lambda cid: calls.append(f"pause:{cid}") or True)
    return calls


def test_live_launch_without_video_ids_creates_nothing(monkeypatch):
    calls = _spy(monkeypatch, ads=["a1"])

    result = orchestrator._launch_tiktok("widget", "https://x", 20.0, {})

    assert result["error"] == "video_ids_required"
    assert calls == []


def test_a_bare_string_is_not_a_list_of_video_ids(monkeypatch):
    calls = _spy(monkeypatch, ads=["a1"])

    result = orchestrator._launch_tiktok("widget", "https://x", 20.0, {"video_ids": "v123"})

    assert result["error"] == "video_ids_required"
    assert calls == []


def test_campaign_left_without_ads_is_paused(monkeypatch):
    calls = _spy(monkeypatch, ads=[])

    result = orchestrator._launch_tiktok("widget", "https://x", 20.0, {"video_ids": ["v1"]})

    assert result["status"] == "error"
    assert calls == ["campaign", "pause:c1"]
