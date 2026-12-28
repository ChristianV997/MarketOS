"""Generated copy must not assert facts (sales, reviews, discounts...) nobody supplied."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from agents.execution.funnel_agent import FunnelAgent
from backend.creation import store_builder
from backend.creation.creative_generator import generate_ad_copy, generate_listing
from backend.creative_intelligence.claim_safety import find_unsupported_copy_claims
from backend.pipeline.ads import _DEFAULT_PRIMARY_TEXT, _PRIMARY_TEXT_TEMPLATES
from backend.pipeline.hooks import _BASE_TEMPLATES, _VARIANT_PREFIXES
from core.creative.hooks import HOOKS

CLEAN_LISTING = {
    "title": "Desk Lamp for Small Workspaces",
    "description": "<p>A compact lamp with an adjustable arm, made from 100% aluminum.</p>",
    "bullets": ["Adjustable arm", "Compact base", "USB powered", "Matte finish", "Folds flat"],
}
CLEAN_ADS = {
    "hooks": ["Meet the desk lamp", "A lamp that folds flat"],
    "angles": ["curiosity", "convenience"],
    "headlines": ["A compact desk lamp", "Light for your desk", "Folds flat"],
    "ctas": ["Shop now", "See details", "Learn more"],
}


def _strings(value):
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    return []


def _reply(monkeypatch, content, provider="litellm"):
    """Fake provider reply; returns the list of prompts it was sent."""
    import backend.inference
    import backend.inference.router

    prompts = []

    def fake(prompt, **_kwargs):
        prompts.append(prompt)
        text = content if isinstance(content, str) else json.dumps(content)
        return SimpleNamespace(content=text, provider=provider)

    monkeypatch.setattr(backend.inference.router, "complete", fake)
    monkeypatch.setattr(backend.inference, "complete", fake)
    return prompts


@pytest.mark.parametrize("content,provider", [("x", "mock"), ("not json", "litellm"), ("[]", "litellm")])
def test_fallback_copy_makes_no_unsupported_claims(monkeypatch, content, provider):
    _reply(monkeypatch, content, provider)
    outputs = [generate_listing("Desk Lamp", 19.99, supplier_days=8),
               generate_listing("Desk Lamp", 19.99),
               generate_ad_copy("Desk Lamp", "tiktok"), generate_ad_copy("Desk Lamp", "meta")]
    for output in outputs:
        assert output["generated_by"] == "template"
        for text in _strings(output):
            assert find_unsupported_copy_claims(text) == [], text
    assert not {"social-proof", "urgency", "authority"} & set(outputs[2]["angles"])


def test_fallback_states_supplier_days_only_when_supplied(monkeypatch):
    _reply(monkeypatch, "x", "mock")
    assert "8 days" in generate_listing("Desk Lamp", 19.99, supplier_days=8)["description"]
    without = generate_listing("Desk Lamp", 19.99)
    assert not any("days" in text for text in _strings(without))
    assert len(without["bullets"]) == 5


def test_build_product_does_not_invent_supplier_days(monkeypatch):
    _reply(monkeypatch, "x", "mock")
    verdict = {"product": "Desk Lamp", "ready_for_creation": True, "retail_price": 19.99, "supplier": {}}
    build = store_builder.build_product(verdict)
    assert build["status"] == "ok"
    assert "days" not in build["listing"]["description"]


def test_clean_llm_copy_is_kept(monkeypatch):
    prompts = _reply(monkeypatch, CLEAN_LISTING)
    listing = generate_listing("Desk Lamp", 19.99)
    assert listing["generated_by"] == "llm" and listing["bullets"] == CLEAN_LISTING["bullets"]
    assert "Do not" in prompts[0] and "reviews" in prompts[0]

    prompts = _reply(monkeypatch, CLEAN_ADS)
    copy = generate_ad_copy("Desk Lamp", "meta")
    assert copy["generated_by"] == "llm" and copy["hooks"] == CLEAN_ADS["hooks"]
    assert "Do not" in prompts[0] and "social-proof" not in prompts[0]


@pytest.mark.parametrize("field,value", [
    ("title", "Best-Selling Desk Lamp"),
    ("description", "<p>Loved by <b>thousands</b> of buyers.</p>"),
    ("bullets", ["Money&#8209;back guarantee"]),
    ("bullets", "Sold out twice"),
])
def test_llm_listing_with_claims_falls_back(monkeypatch, field, value):
    _reply(monkeypatch, {**CLEAN_LISTING, field: value})
    assert generate_listing("Desk Lamp", 19.99)["generated_by"] == "template"


@pytest.mark.parametrize("field,value", [
    ("hooks", ["Sold Out 3x"]),
    ("hooks", "Sold Out 3x"),
    ("headlines", ["50% Off Today"]),
    ("ctas", ["Claim the Deal"]),
])
def test_llm_ad_copy_with_claims_falls_back(monkeypatch, field, value):
    _reply(monkeypatch, {**CLEAN_ADS, field: value})
    assert generate_ad_copy("Desk Lamp", "tiktok")["generated_by"] == "template"


def test_llm_ad_copy_drops_unsupported_angles(monkeypatch):
    _reply(monkeypatch, {**CLEAN_ADS, "angles": ["urgency", "curiosity"]})
    assert generate_ad_copy("Desk Lamp", "tiktok")["angles"] == ["curiosity"]


@pytest.mark.parametrize("text", [
    "Thousands of happy customers", "Rated 4.9/5", "Rated 4.8 out of 5", "47,000 5-star reviews",
    "★★★★★", "Sold Out 3x", "S<b>old</b> out", "50% Off Today", "Save $20 now", "Only 3 left", "Selling fast",
    "Limited-time pricing", "Hurry, ends tonight", "Free shipping", "Ships in 2 days",
    "30-day money-back guarantee", "Clinically proven", "See results in 7 days", "Going viral",
    "Dermatologist recommended", "I tried this and it changed my life", "#1 desk lamp",
    "Don’t miss out", "Everyone is switching", "Cures back pain", "Award-winning design",
])
def test_filter_flags(text):
    assert find_unsupported_copy_claims(text)


@pytest.mark.parametrize("text", [
    "100% cotton", "Secure clip", "Crunchy dog treats", "Shop now", "Price: $19.99",
    "Includes 5 pieces", "A closer look at the desk lamp", "Turns off after 30 minutes",
])
def test_filter_leaves_ordinary_product_copy(text):
    assert find_unsupported_copy_claims(text) == []


def test_filter_ignores_words_in_the_supplied_product_name():
    assert find_unsupported_copy_claims("Meet the 5 Star Lantern", product="5 Star Lantern") == []
    assert find_unsupported_copy_claims("5 Star Lantern: sold out", product="5 Star Lantern")


def test_generate_creative_rejects_claims(monkeypatch):
    from core.creative.generator import generate_creative

    prompts = _reply(monkeypatch, "Loved by thousands. 50% off today!")
    assert generate_creative("Desk Lamp", "social-proof").startswith("[Script]")
    assert "Do not" in prompts[0]


def test_static_templates_make_no_claims():
    templates = [*HOOKS, *_BASE_TEMPLATES, *_VARIANT_PREFIXES.values(),
                 *_PRIMARY_TEXT_TEMPLATES.values(), _DEFAULT_PRIMARY_TEXT]
    pod = SimpleNamespace(id="p1", product="Desk Lamp", platform="tiktok")
    templates.append(FunnelAgent().build(pod)["headline"])
    for text in templates:
        assert find_unsupported_copy_claims(text) == [], text
