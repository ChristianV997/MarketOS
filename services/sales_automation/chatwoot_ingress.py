"""Normalize signed Chatwoot text events into the canonical supervised inbox.

Local-only boundary: callers supply a preconfigured installation/account/inbox
binding plus verification and identity material from trusted configuration,
never from the request. No endpoint, delivery store, provider call or send.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import math
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Mapping, Sequence

from backend.contracts.events import Event

from .pilot import PilotInbox, _token

_MAX_BODY = 128 * 1024
_MAX_MESSAGE = 4000
_MAX_SIGNATURE_AGE = 300
_MAX_FUTURE_SKEW = 60
_POSITIVE_ID = re.compile(r"^[1-9][0-9]{0,18}$")
_SIGNATURE = re.compile(r"^sha256=[0-9a-f]{64}$")
_TIMESTAMP = re.compile(r"^[1-9][0-9]{0,11}$")
_CHANNEL_MAP = {
    "Channel::Whatsapp": "whatsapp",
    "Channel::Instagram": "instagram",
    "Channel::FacebookPage": "messenger",
    "Channel::Email": "email",
    "Channel::WebWidget": "webchat",
}
_EMAIL = re.compile(r"(?i)[a-z0-9._%+-]{1,64}@[a-z0-9.-]{1,253}\.[a-z]{2,63}")
_LINK = re.compile(r"(?i)https?://[^\s<>]+")
_PHONE = re.compile(r"(?<!\w)\+?\d[0-9(). -]{6,24}\d(?!\w)")


class ChatwootIngressError(ValueError):
    """Static, sanitized rejection reason; never includes request content."""


def _provider_id(value: object) -> str:
    if type(value) is int:
        value = str(value)
    if not isinstance(value, str) or not _POSITIVE_ID.fullmatch(value):
        raise ChatwootIngressError("invalid_provider_identifier")
    return value


def _require_dict(value: object) -> dict:
    if not isinstance(value, dict):
        raise ChatwootIngressError("invalid_message_schema")
    return value


@dataclass(frozen=True)
class ChatwootInboxBinding:
    """Operator-selected mapping to the existing workspace-bound PilotInbox."""

    inbox: PilotInbox
    installation_ref: str
    account_id: str
    provider_inbox_id: str

    def __post_init__(self) -> None:
        if not isinstance(self.inbox, PilotInbox):
            raise ChatwootIngressError("invalid_inbox_binding")
        _token(self.installation_ref)
        object.__setattr__(self, "account_id", _provider_id(self.account_id))
        object.__setattr__(self, "provider_inbox_id", _provider_id(self.provider_inbox_id))

    def _alias(self, kind: str, value: str, identity_material: bytes) -> str:
        if not isinstance(identity_material, bytes) or len(identity_material) < 32:
            raise ChatwootIngressError("identity_material_unavailable")
        scope = (
            "chatwoot-scoped-v1", self.inbox.workspace_id, self.inbox.inbox_id,
            self.inbox.channel, self.installation_ref, self.account_id,
            self.provider_inbox_id, kind, value,
        )
        data = json.dumps(scope, separators=(",", ":")).encode("utf-8")
        return hmac.new(identity_material, data, hashlib.sha256).hexdigest()

    def contact_alias(self, contact_id: object, *, identity_material: bytes) -> str:
        """Derive consent lineage from an already verified provider contact ID."""
        return self._alias("contact", _provider_id(contact_id), identity_material)

    def conversation_alias(self, conversation_id: object, *, identity_material: bytes) -> str:
        return self._alias("conversation", _provider_id(conversation_id), identity_material)


def _header_values(headers: Mapping[str, str] | Sequence[tuple[str, str]]) -> tuple[str, str]:
    pairs = headers.items() if isinstance(headers, Mapping) else headers
    selected: dict[str, str] = {}
    for name, value in pairs:
        if not isinstance(name, str):
            raise ChatwootIngressError("invalid_signature_headers")
        key = name.lower()
        if key not in {"x-chatwoot-timestamp", "x-chatwoot-signature"}:
            continue
        if key in selected or not isinstance(value, str):
            raise ChatwootIngressError("invalid_signature_headers")
        selected[key] = value
    timestamp = selected.get("x-chatwoot-timestamp", "")
    signature = selected.get("x-chatwoot-signature", "")
    if not _TIMESTAMP.fullmatch(timestamp) or not _SIGNATURE.fullmatch(signature):
        raise ChatwootIngressError("invalid_signature_headers")
    # Delivery ID is optional and not included in the signed data. It must
    # never become the canonical identity or suppress a different message.
    return timestamp, signature


def _verify(
    raw_body: bytes, headers: Mapping[str, str] | Sequence[tuple[str, str]], *,
    signing_material: bytes, now: float,
) -> int:
    if not isinstance(raw_body, bytes) or not 0 < len(raw_body) <= _MAX_BODY:
        raise ChatwootIngressError("invalid_body_size")
    if not isinstance(signing_material, bytes) or len(signing_material) < 16:
        raise ChatwootIngressError("verification_material_unavailable")
    if isinstance(now, bool) or not isinstance(now, (int, float)) or not math.isfinite(now) or now <= 0:
        raise ChatwootIngressError("invalid_receiver_time")
    timestamp, signature = _header_values(headers)
    signed_at = int(timestamp)
    if now - signed_at > _MAX_SIGNATURE_AGE or signed_at - now > _MAX_FUTURE_SKEW:
        raise ChatwootIngressError("signature_timestamp_outside_window")
    expected = "sha256=" + hmac.new(signing_material, timestamp.encode("ascii") + b"." + raw_body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise ChatwootIngressError("invalid_signature")
    return signed_at


def _unique_pairs(pairs: list[tuple[str, object]]) -> dict:
    result: dict = {}
    for key, value in pairs:
        if key in result:
            raise ChatwootIngressError("ambiguous_json")
        result[key] = value
    return result


def _invalid_constant(_value: str) -> None:
    raise ChatwootIngressError("invalid_json")


def _message_time(value: object, *, signed_at: int, now: float) -> float:
    try:
        if type(value) in {int, float}:
            occurred = float(value)
        elif isinstance(value, str) and len(value) <= 48:
            # Rails emits ISO timestamps; the documented integer epoch format
            # and older explicit UTC suffix are also normalized without guessing timezone.
            if value.endswith(" UTC"):
                value = value[:-4] + "+00:00"
            parsed = datetime.fromisoformat(value)
            if parsed.tzinfo is None:
                raise ValueError
            occurred = parsed.timestamp()
        else:
            raise ValueError
    except (ValueError, OverflowError, OSError):
        raise ChatwootIngressError("invalid_message_timestamp") from None
    if not math.isfinite(occurred) or not 0 < occurred <= min(now, signed_at + _MAX_FUTURE_SKEW):
        raise ChatwootIngressError("invalid_message_timestamp")
    return occurred


def _minimize_message(value: object) -> tuple[str, str]:
    if not isinstance(value, str) or not value.strip() or len(value) > _MAX_MESSAGE:
        raise ChatwootIngressError("invalid_message_text")
    try:
        value.encode("utf-8", errors="strict")
    except UnicodeError:
        raise ChatwootIngressError("invalid_message_text") from None
    if any(ord(char) < 32 and char not in "\n\r\t" for char in value):
        raise ChatwootIngressError("invalid_message_text")
    minimized = _LINK.sub("[link omitted]", value)
    minimized = _EMAIL.sub("[email omitted]", minimized)
    minimized = _PHONE.sub(
        lambda match: "[phone omitted]" if sum(char.isdigit() for char in match.group()) >= 7 else match.group(),
        minimized,
    )
    if len(minimized) > _MAX_MESSAGE:
        raise ChatwootIngressError("invalid_message_text")
    return value, minimized


def normalize_signed_chatwoot_inbound(
    raw_body: bytes, headers: Mapping[str, str] | Sequence[tuple[str, str]], *,
    binding: ChatwootInboxBinding, signing_material: bytes, identity_material: bytes, now: float,
) -> Event:
    """Authenticate the exact bytes, validate scope and yield one Event.

    Each retry of the same message (including a fresh signature or changed
    nested conversation snapshot) yields the same canonical identity and hash.
    A keyed commitment detects conflicting original text even if redaction
    removes the differing contact detail. The existing inbox replay detects
    these conflicts. Durable replay protection is a future caller obligation.
    """
    if not isinstance(binding, ChatwootInboxBinding):
        raise ChatwootIngressError("invalid_inbox_binding")
    signed_at = _verify(raw_body, headers, signing_material=signing_material, now=now)
    if not isinstance(identity_material, bytes) or len(identity_material) < 32 or hmac.compare_digest(identity_material, signing_material):
        raise ChatwootIngressError("identity_material_unavailable")
    try:
        data = _require_dict(json.loads(
            raw_body.decode("utf-8"), object_pairs_hook=_unique_pairs, parse_constant=_invalid_constant,
        ))
    except ChatwootIngressError:
        raise
    except (UnicodeError, ValueError, RecursionError, OverflowError):
        raise ChatwootIngressError("invalid_json") from None
    if data.get("event") != "message_created":
        raise ChatwootIngressError("unsupported_event")
    direction = data.get("message_type")
    content_type = data.get("content_type")
    if (not (direction == "incoming" or type(direction) is int and direction == 0)
            or data.get("private") is not False):
        raise ChatwootIngressError("not_public_inbound_message")
    if not (content_type == "text" or type(content_type) is int and content_type == 0) or data.get("attachments"):
        raise ChatwootIngressError("unsupported_message_content")

    account, provider_inbox = _require_dict(data.get("account")), _require_dict(data.get("inbox"))
    conversation, sender = _require_dict(data.get("conversation")), _require_dict(data.get("sender"))
    contact_inbox = _require_dict(conversation.get("contact_inbox"))
    if (
        _provider_id(account.get("id")) != binding.account_id
        or _provider_id(provider_inbox.get("id")) != binding.provider_inbox_id
        or _provider_id(conversation.get("inbox_id")) != binding.provider_inbox_id
        or _provider_id(contact_inbox.get("inbox_id")) != binding.provider_inbox_id
    ):
        raise ChatwootIngressError("tenant_scope_mismatch")
    for obj in (conversation, sender, provider_inbox):
        if "account_id" in obj and _provider_id(obj["account_id"]) != binding.account_id:
            raise ChatwootIngressError("tenant_scope_mismatch")
        if "account" in obj and _provider_id(_require_dict(obj["account"]).get("id")) != binding.account_id:
            raise ChatwootIngressError("tenant_scope_mismatch")
    channel = conversation.get("channel")
    if not isinstance(channel, str) or _CHANNEL_MAP.get(channel) != binding.inbox.channel:
        raise ChatwootIngressError("channel_scope_mismatch")
    if "channel_type" in provider_inbox and provider_inbox["channel_type"] != channel:
        raise ChatwootIngressError("channel_scope_mismatch")
    # Contact#webhook_data in Chatwoot v4.18.0 has an account but no
    # push-event type. Require that account evidence for the untyped form;
    # explicit non-contact types and mismatched contact-inbox IDs still fail.
    if (
        ("type" in sender and sender["type"] != "contact")
        or ("type" not in sender and "account" not in sender)
        or _provider_id(sender.get("id")) != _provider_id(contact_inbox.get("contact_id"))
    ):
        raise ChatwootIngressError("sender_scope_mismatch")

    contact_ref = binding.contact_alias(sender["id"], identity_material=identity_material)
    conversation_ref = binding.conversation_alias(conversation.get("id"), identity_material=identity_material)
    message_ref = binding._alias("message", _provider_id(data.get("id")), identity_material)
    original, minimized = _minimize_message(data.get("content"))
    occurred_at = _message_time(data.get("created_at"), signed_at=signed_at, now=now)
    aggregate_id = binding.inbox.conversation_id(contact_ref, conversation_ref)
    return Event(
        event_id=binding._alias("event", message_ref, identity_material),
        workspace_id=binding.inbox.workspace_id,
        aggregate_type="sales_conversation",
        aggregate_id=aggregate_id,
        event_type="sales.inbound_message",
        schema_version=1,
        occurred_at=occurred_at,
        correlation_id=aggregate_id,
        actor=binding.inbox.lead_id(contact_ref),
        source="chatwoot",
        payload={
            "inbox_id": binding.inbox.inbox_id, "channel": binding.inbox.channel,
            "contact_id": contact_ref, "conversation_id": conversation_ref,
            "message_id": message_ref, "direction": "incoming", "private": False,
            "message": minimized,
        },
        metadata={
            "identity_scheme": "chatwoot_scoped_hmac_v1",
            "provider_signature_verified": True,
            "source_text_commitment": binding._alias("content", message_ref + ":" + original, identity_material),
        },
    )
