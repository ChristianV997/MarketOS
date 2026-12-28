from __future__ import annotations
import html
import re
import unicodedata
from typing import Any

_BLOCKED = {"guarantee": "guaranteed outcome", "guaranteed": "guaranteed outcome", "roi": "ROI claim", "roas": "ROAS claim", "profit": "profit claim", "conversion": "conversion claim", "clinically proven": "medical substantiation claim", "cure": "medical treatment claim", "treat": "medical treatment claim", "limited time": "false scarcity risk", "only today": "false urgency risk", "testimonial": "testimonial requires verified permissioned evidence", "review": "review claim requires verified evidence", "before and after": "deceptive before/after risk", "certified": "certification requires evidence"}
_CAUTION = {"best": "comparative claim requires evidence", "#1": "ranking claim requires evidence", "proven": "proof claim requires evidence", "viral": "performance claim requires evidence", "made in": "origin claim requires evidence", "non-toxic": "safety/material claim requires evidence"}

def detect_prohibited_claims(text: str, context: dict[str, Any] | None = None) -> dict[str, Any]:
    value = str(text or ""); lower = value.lower(); blocked = [why for term, why in _BLOCKED.items() if term in lower]; caution = [why for term, why in _CAUTION.items() if term in lower]
    return {"status": "blocked" if blocked else "caution" if caution else "safe", "blocked_reasons": blocked + caution, "required_evidence": ["direct, permissioned, product-specific substantiation" for _ in blocked + caution], "limitations": ["Creative copy is a draft and must be reviewed before any use."]}

def validate_claim_substantiation(claim: str, evidence_basis: list[dict[str, Any]], product_report: Any | None = None, market_report: Any | None = None) -> dict[str, Any]:
    result = detect_prohibited_claims(claim)
    if result["status"] == "safe" and not evidence_basis: result.update(status="caution", blocked_reasons=["claim has no linked evidence"], required_evidence=["product-specific supporting evidence"])
    return result

def sanitize_creative_claim(claim: str, evidence_basis: list[dict[str, Any]], context: dict[str, Any] | None = None) -> dict[str, Any]:
    result = validate_claim_substantiation(claim, evidence_basis)
    if result["status"] == "blocked": result["safe_text"] = "Draft hypothesis: explore whether this product may fit the stated use case; substantiate before use."
    elif result["status"] == "caution": result["safe_text"] = f"Draft hypothesis: {str(claim).rstrip('.')} (validate before use)."
    else: result["safe_text"] = str(claim)
    return result


# Factual assertions generated sales copy may not make without supplied evidence.
# Deliberately broad: a false positive only costs the caller its neutral template.
_COPY_CLAIMS = {
    "sales or popularity": r"\b(?:thousands|millions|hundreds)\b|\bsold\b|\bbest ?sell(?:er|ers|ing)\b|\bviral\b|\btrending\b|\beveryone(?: is|'s)\b|\b(?:loved|trusted) by\b|\bselling (?:out|fast)\b|\bjoin \d",
    "customers or reviews": r"\b(?:customers?|buyers?|shoppers?|reviewers?|reviews?|reviewed|testimonials?)\b|\bi(?:'ve| have)? (?:tried|bought|used|ordered|was skeptical|didn't believe)\b|\bchanged my life\b",
    "rating or ranking": r"\b(?:\d(?:\.\d)?|five) ?stars?\b|[\u2605\u2b50]|\b\d(?:\.\d)? ?(?:/|out of) ?5\b|\b(?:top|highly|best) rated\b|#1\b|\bnumber one\b|\bno\. ?1\b|\baward\b|\bas seen on\b",
    "discount": r"\b\d+ ?% (?:off|discount|less|savings?)|\bdiscount(?:s|ed)?\b|\bsave (?:up to )?[$\u20ac\u00a3]?\d|\bsavings\b|\bhalf (?:price|off)\b|\bdeals?\b|\bsale\b|\bcoupons?\b|\bpromo\b|\bwas [$\u20ac\u00a3]\d|\blowest price\b|\bbuy one get one\b|\bbogo\b",
    "stock or urgency": r"\blimited (?:time|stock|edition|offer|quantit(?:y|ies)|supply)\b|\bonly (?:\d+|a few) (?:left|remaining)\b|\b(?:in|low|out of) stock\b|\bwhile (?:stocks?|supplies) last\b|\balmost gone\b|\bbefore (?:it's|they're) gone\b|\b(?:today only|only today|last chance|hurry|act (?:now|fast)|final hours)\b|\bends (?:soon|today|tonight|tomorrow)\b|\bdon't miss\b|\brunning (?:out|low)\b",
    "shipping": r"\bfree (?:\w+ )?(?:shipping|delivery|returns?)\b|\b(?:fast|quick|express|overnight|same day|next day) (?:\w+ )?(?:shipping|delivery)\b|\b(?:ships|shipped|delivered|arrives) (?:in|within|today|tomorrow|free)\b",
    "guarantee": r"\bguarante\w*|\bmoney back\b|\b(?:risk free|zero risk|no risk)\b|\bwarrant(?:y|ies)\b|\brefund\w*",
    "results or endorsement": r"\bproven\b|\bclinical(?:ly)?\b|\bresults\b|\b(?:cures?|heals?)\b|\bpain (?:relief|free)\b|\brelieves?\b|\bweight loss\b|\bbefore (?:and|&|vs\.?) after\b|\b(?:doctor|dermatologist|expert)s? (?:recommend(?:ed|s)?|approved|tested)\b|\bfda\b|\bcertified\b",
}
_COPY_CLAIM_PATTERNS = {why: re.compile(pattern) for why, pattern in _COPY_CLAIMS.items()}

COPY_CLAIM_RULES = (
    "Do not state or imply anything about sales, popularity, customers, reviews, ratings, "
    "awards, stock levels, discounts, deadlines, urgency, shipping speed, guarantees, "
    "refunds, endorsements, or results. Do not write first-person testimonials. "
    "Describe only what the product is; do not invent specifications."
)


def _normalize_copy(text: str) -> str:
    value = unicodedata.normalize("NFKC", text).replace("\u2019", "'").lower()
    value = "".join(ch for ch in value if unicodedata.category(ch) != "Cf")
    return " ".join(re.sub(r"[-\u2010-\u2015]", " ", value).split())


def find_unsupported_copy_claims(text: str, *, product: str = "") -> list[str]:
    """Return the kinds of unsupported factual claims found in English sales copy.

    HTML is ignored, and so are words that are part of the supplied *product* name.
    """
    raw = html.unescape(str(text or ""))
    # Tags may split a word or separate two, so check the text both ways.
    variants = [_normalize_copy(re.sub(r"<[^>]*>", gap, raw)) for gap in ("", " ")]
    name = _normalize_copy(str(product or ""))
    if name:
        mask = re.compile(rf"(?<!\w){re.escape(name)}(?!\w)")
        variants = [mask.sub("this item", value) for value in variants]
    return [why for why, pattern in _COPY_CLAIM_PATTERNS.items() if any(pattern.search(v) for v in variants)]
