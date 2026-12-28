"""backend.creation.creative_generator — dropship listing + ad copy.

Routed through the central inference kernel (backend.inference.router) like
core/creative/generator.py: real providers when configured, deterministic
domain templates otherwise, so creation works offline and in tests.

The LLM path asks for strict JSON; any parse failure falls back to the
deterministic template rather than surfacing malformed copy downstream. So
does copy asserting facts nobody supplied (sales, reviews, discounts, ...).
"""
from __future__ import annotations

import json
import logging
from typing import Any

from backend.creative_intelligence.claim_safety import (
    COPY_CLAIM_RULES,
    find_unsupported_copy_claims,
)

_log = logging.getLogger(__name__)

_DEFAULT_ANGLES = ["problem-solution", "curiosity", "demonstration", "convenience", "product-details"]

_PLATFORM_TONE = {
    "tiktok": "casual, trendy, native to TikTok — hook in the first line",
    "meta":   "relatable and trust-building, benefit-led",
    "google": "search-intent focused, specific",
}


def _complete_json(prompt: str, max_tokens: int = 512) -> dict | None:
    """Run the prompt through the inference kernel; return parsed JSON or None.

    None means "use the deterministic fallback" — either no real provider is
    configured (MockProvider), the call failed, or the output wasn't JSON.
    """
    try:
        from backend.inference.router import complete
        response = complete(prompt, max_tokens=max_tokens)
        if response.provider == "mock" or not response.content.strip():
            return None
        text = response.content.strip()
        # Providers often wrap JSON in code fences; strip them before parsing
        if text.startswith("```"):
            text = text.strip("`")
            if text.startswith("json"):
                text = text[4:]
        return json.loads(text)
    except (KeyboardInterrupt, SystemExit):
        raise
    except Exception as exc:
        _log.debug("creative_llm_failed error=%s", exc)
        return None


def _as_list(value: Any) -> list:
    """Return *value* if it is a list, else [] (a bare string must not be split up)."""
    return value if isinstance(value, list) else []


def _makes_unsupported_claims(texts: list[str], product: str) -> bool:
    claims = sorted({c for t in texts for c in find_unsupported_copy_claims(t, product=product)})
    if claims:
        _log.warning("creative_llm_rejected product=%r unsupported_claims=%s", product, claims)
    return bool(claims)


# ── product listing ───────────────────────────────────────────────────────────

def generate_listing(product: str, price: float, supplier_days: int | None = None) -> dict[str, Any]:
    """Generate a store product listing: title, description, bullet points."""
    prompt = (
        f"Write a Shopify product listing for '{product}' priced at ${price:.2f}. "
        "Return STRICT JSON with keys: title (string, <=70 chars), "
        "description (string, 2-3 paragraphs of HTML), "
        "bullets (array of exactly 5 short descriptive strings). "
        f"{COPY_CLAIM_RULES} "
        "No markdown, no code fences — raw JSON only."
    )
    result = _complete_json(prompt)
    if isinstance(result, dict) and result.get("title") and _as_list(result.get("bullets")):
        result.setdefault("description", "")
        description = str(result["description"])
        # Preserve the listing contract even when a configured provider omits
        # the requested price from otherwise valid copy.
        price_text = f"{price:.2f}"
        if price_text not in description:
            description = f"{description}<p>Price: ${price_text}</p>"
        title = str(result["title"])[:70]
        bullets = [str(b) for b in result["bullets"]][:5]
        if not _makes_unsupported_claims([title, description, *bullets], product):
            return {
                "title": title,
                "description": description,
                "bullets": bullets,
                "generated_by": "llm",
            }
    return _fallback_listing(product, price, supplier_days)


def _fallback_listing(product: str, price: float, supplier_days: int | None) -> dict[str, Any]:
    # State only what the caller supplied: product, price, supplier estimate.
    if supplier_days is None:
        shipping = "Check the shipping details before ordering"
    else:
        shipping = f"Estimated supplier fulfillment time: {supplier_days} days"
    return {
        "title": product[:70],
        "description": (
            f"<p>Meet the {product}. See the photos and product details to "
            f"decide whether it fits your needs.</p>"
            f"<p>{shipping}. Price: ${price:.2f}</p>"
        ),
        "bullets": [
            f"Product: {product}",
            f"Price: ${price:.2f}",
            shipping,
            "See the photos for a closer look",
            "Read the product details before ordering",
        ],
        "generated_by": "template",
    }


# ── ad copy ───────────────────────────────────────────────────────────────────

def generate_ad_copy(product: str, platform: str = "tiktok") -> dict[str, Any]:
    """Generate platform-native ad copy: hooks, angles, headlines, CTAs."""
    tone = _PLATFORM_TONE.get(platform, "persuasive and benefit-focused")
    prompt = (
        f"Write ad copy for '{product}' on {platform}. Tone: {tone}. "
        "Return STRICT JSON with keys: hooks (array of 5 short scroll-stopping "
        f"openers), angles (array drawn from: {', '.join(_DEFAULT_ANGLES)}), "
        "headlines (array of 3, <=40 chars), "
        "ctas (array of 3 short calls to action). "
        f"{COPY_CLAIM_RULES} Raw JSON only."
    )
    result = _complete_json(prompt)
    if isinstance(result, dict) and _as_list(result.get("hooks")):
        hooks = [str(h) for h in result["hooks"]][:5]
        headlines = [str(h)[:40] for h in _as_list(result.get("headlines"))][:3]
        ctas = [str(c) for c in _as_list(result.get("ctas"))][:3]
        angles = [a for a in _as_list(result.get("angles")) if a in _DEFAULT_ANGLES][:5]
        if not _makes_unsupported_claims([*hooks, *headlines, *ctas], product):
            return {
                "product": product,
                "platform": platform,
                "hooks": hooks,
                "angles": angles or list(_DEFAULT_ANGLES),
                "headlines": headlines,
                "ctas": ctas,
                "generated_by": "llm",
            }
    return _fallback_ad_copy(product, platform)


def _fallback_ad_copy(product: str, platform: str) -> dict[str, Any]:
    return {
        "product": product,
        "platform": platform,
        "hooks": [
            f"Meet the {product}",
            f"A closer look at the {product}",
            f"Here's what the {product} looks like",
            f"Looking for a {product}?",
            f"See the {product} up close",
        ],
        "angles": list(_DEFAULT_ANGLES),
        "headlines": [
            f"Meet the {product}"[:40],
            f"{product}: See the Details"[:40],
            f"A Closer Look: {product}"[:40],
        ],
        "ctas": ["Shop Now", "See Details", "Learn More"],
        "generated_by": "template",
    }
