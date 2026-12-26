"""Single-inbox supervised sales replay; local review only, never a webhook or sender."""
from __future__ import annotations

import json
import math
import re
import unicodedata
from dataclasses import dataclass
from typing import Mapping, Sequence

from backend.contracts.events import Event
from backend.identity.repository import OWNER_TYPE
from backend.identity.roles import INTERNAL_OPERATOR
from backend.identity.workspaces import WorkspaceAccess
from backend.vector.normalization import deterministic_id

from .appointment_flow import create_appointment_handoff, handle_chat_turn
from .schemas import ChatSession, ChatTurn

_CHANNELS = {"whatsapp", "instagram", "messenger", "email", "webchat"}
_OPAQUE_IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")
_OPT_OUT = re.compile(
    r"\b(?:unsubscribe|opt[ -]out|stop\s+(?:messaging|contacting|sending|texting|emailing)|"
    r"(?:do\s+not|don['’]t)\s+(?:(?:message|text|contact|email)\s+me|"
    r"send\s+me\s+(?:(?:any|more|further)\s+)*(?:messages?|emails?))|"
    r"do\s+not\s+contact|don't\s+contact|no\s+more\s+messages|"
    r"dar(?:me)?\s+de\s+baja|no\s+(?:me\s+)?contact(?:en|es|ar)|"
    r"no\s+(?:me\s+)?(?:mand(?:en|es)|env[ií](?:en|es))\s+(?:m[aá]s\s+)?mensajes|"
    r"no\s+quiero\s+recibir)\b", re.I,
)
_SENSITIVE = re.compile(
    r"\b(?:price|prices|cost|quote|stock|available|availability|delivery|shipping|guarantee|"
    r"refund|payment|pay|book|appointment|precio|precios|costo|cotizaci[oó]n|existencias|"
    r"disponible|disponibilidad|entrega|env[ií]o|garant[ií]a|reembolso|pago|pagar|cita)\b", re.I,
)
_SUPPORT = re.compile(r"\b(?:complaint|broken|not working|refund|reembolso|queja|no funciona|defectuoso)\b", re.I)
_INTERROGATIVE = re.compile(
    r"^(?:what|when|where|which|who|why|how|can|could|do|does|is|are|will|"
    r"cu[aá]l|qu[eé]|cu[aá]ndo|d[oó]nde|c[oó]mo|cu[aá]nto|puedo|tienen|hay)\b", re.I,
)
_HANDOFF = "A member of our team can help confirm that information."
_FOLLOWUP = "Just checking in. Would you like any additional information?"
_WINDOW_SECONDS = 24 * 60 * 60
_FOLLOWUP_MIN_SECONDS = 2 * 60 * 60


def _token(value: object) -> str:
    if not isinstance(value, str) or not _OPAQUE_IDENTIFIER_PATTERN.fullmatch(value):
        raise ValueError("invalid sales event binding or opaque identifier")
    return value


def _key(kind: str, *parts: str) -> str:
    return deterministic_id(kind, json.dumps(parts, separators=(",", ":")))


@dataclass(frozen=True)
class PilotInbox:
    workspace_id: str
    inbox_id: str
    channel: str
    vertical: str
    context_ref: str

    def __post_init__(self) -> None:
        for value in (self.workspace_id, self.inbox_id, self.vertical, self.context_ref):
            _token(value)
        if self.channel not in _CHANNELS:
            raise ValueError("unsupported sales channel")

    def lead_id(self, contact_id: str) -> str:
        return _key("sales_lead", self.workspace_id, self.inbox_id, self.channel, _token(contact_id))

    def conversation_id(self, contact_id: str, conversation_id: str) -> str:
        return _key("sales_conversation", self.lead_id(contact_id), _token(conversation_id))


@dataclass
class _Conversation:
    session: ChatSession
    lead_id: str
    last_event: Event | None = None
    draft: str | None = None
    handoff_reason: str | None = None


@dataclass
class _Lead:
    consent_ref: str | None = None
    opted_out: bool = False


def _normalize_question(text: str) -> str:
    return " ".join(text.casefold().strip(" ¿?¡!").split())


def _approved_faq(context: Mapping[str, str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for question, answer in context.items():
        if not isinstance(question, str) or not isinstance(answer, str):
            raise ValueError("invalid approved sales context")
        normalized = _normalize_question(question)
        if not normalized or not answer.strip() or len(answer) > 2000 or normalized in result:
            raise ValueError("invalid approved sales context")
        result[normalized] = answer
    return result


def _is_opt_out(message: str) -> bool:
    # Normalize common command punctuation, whitespace and full-width letters
    # without treating a phrase such as "stop all the noise" as a command.
    normalized = unicodedata.normalize("NFKC", message).casefold().strip()
    command = " ".join(normalized.replace(",", " ").strip(".!?¡¿").split())
    return (
        command in {
            "stop", "stopall", "stop all", "cancel", "end", "baja", "salir",
            "unsubscribe", "unsubscribe all", "remove me", "no más mensajes",
            "no mas mensajes", "cancelar suscripción", "cancelar suscripcion",
        }
        or bool(re.fullmatch(r"(?:stop(?: all)?|stopall|unsubscribe(?: all)?|baja)(?: please| por favor)?", command))
        or bool(_OPT_OUT.search(normalized))
    )


def _validate_events(events: Sequence[Event], inbox: PilotInbox, as_of: float) -> tuple[list[Event], int]:
    """Validate the full replay before projecting drafts; reject conflicts and collapse equivalent retries."""
    seen: dict[str, str] = {}
    messages: dict[str, tuple[object, ...]] = {}
    conversation_contacts: dict[str, str] = {}
    ordered: list[Event] = []
    duplicates = 0
    for event in sorted(events, key=lambda e: (e.occurred_at, e.event_id)):
        if (
            event.workspace_id != inbox.workspace_id or event.schema_version != 1
            or event.aggregate_type != "sales_conversation" or not 0 <= event.occurred_at <= as_of
            or event.payload.get("live_authority") is True or event.metadata.get("live_authority") is True
        ):
            raise ValueError("sales event scope, timestamp or authority invalid")
        _token(event.event_id)
        payload = event.payload
        if payload.get("inbox_id") != inbox.inbox_id or payload.get("channel") != inbox.channel:
            raise ValueError("sales event inbox or channel mismatch")
        contact_id = _token(payload.get("contact_id"))
        conversation_id = _token(payload.get("conversation_id"))
        if event.aggregate_id != inbox.conversation_id(contact_id, conversation_id):
            raise ValueError("sales event aggregate mismatch")
        if event.correlation_id is not None and event.correlation_id != event.aggregate_id:
            raise ValueError("sales event correlation mismatch")
        if event.actor is not None and event.actor != inbox.lead_id(contact_id):
            raise ValueError("sales event actor mismatch")
        prior_contact = conversation_contacts.setdefault(conversation_id, contact_id)
        if prior_contact != contact_id:
            raise ValueError("conflicting sales conversation contact")
        event_hash = event.replay_hash()
        if event.event_id in seen:
            if seen[event.event_id] != event_hash:
                raise ValueError("conflicting sales event identity")
            duplicates += 1
            continue
        seen[event.event_id] = event_hash
        if event.event_type == "sales.inbound_message":
            if (event.source != "chatwoot" or payload.get("direction") != "incoming"
                    or payload.get("private", False) is not False):
                raise ValueError("not an inbound customer message")
            message_id = _token(payload.get("message_id"))
            message = payload.get("message")
            if not isinstance(message, str) or not message.strip() or len(message) > 4000:
                raise ValueError("invalid bounded inbound text")
            fingerprint = (contact_id, conversation_id, message, event.occurred_at, event.metadata.get("source_text_commitment"))
            if message_id in messages:
                if messages[message_id] != fingerprint:
                    raise ValueError("conflicting provider message identity")
                duplicates += 1
                continue
            messages[message_id] = fingerprint
        elif event.event_type == "sales.outreach_consent":
            # Separate normalized operator evidence, not an inbound webhook flag.
            if event.source != "marketos.operator" or type(payload.get("granted")) is not bool:
                raise ValueError("invalid outreach consent evidence")
            _token(payload.get("evidence_ref"))
        else:
            raise ValueError("unsupported sales event type")
        ordered.append(event)
    return ordered, duplicates


def _project_message(conversation: _Conversation, event: Event, faq: dict[str, str]) -> None:
    message = event.payload["message"]
    session = conversation.session
    conversation.last_event = event
    if conversation.handoff_reason is not None:
        session.turns.append(ChatTurn("lead", message, event.occurred_at))
        conversation.draft = None
        return
    handle_chat_turn(session, message)
    # Replace simulation wall-clock time and simulated reply with the event
    # time and context-reviewed draft.
    for turn in session.turns[-2:]:
        turn.ts = event.occurred_at
    if _SENSITIVE.search(message):
        conversation.handoff_reason = "commercial_terms_require_verification"
    elif _SUPPORT.search(message):
        conversation.handoff_reason = "support_requires_human_review"
    elif session.handed_off:
        conversation.handoff_reason = session.handoff_reason or "human_review"
    elif _normalize_question(message) in faq:
        answer = faq[_normalize_question(message)]
        if _SENSITIVE.search(answer):
            conversation.handoff_reason = "commercial_terms_require_verification"
        else:
            conversation.draft = answer
    elif "?" in message or _INTERROGATIVE.search(message.strip(" ¿")):
        conversation.handoff_reason = "no_approved_answer"
    else:
        conversation.draft = session.turns[-1].message if session.turns[-1].speaker == "bot" else None
    if conversation.handoff_reason is not None:
        session.handed_off = True
        session.handoff_reason = conversation.handoff_reason
        conversation.draft = _HANDOFF
    if session.turns and session.turns[-1].speaker == "bot":
        session.turns[-1].message = conversation.draft or ""


def replay_supervised_inbox(
    events: Sequence[Event], *, access: WorkspaceAccess, inbox: PilotInbox,
    approved_faq_context: Mapping[str, str], as_of: float,
) -> dict[str, object]:
    """Internal projection. Access must be server-resolved, policy and FAQ
    operator-configured, and events normalized before this call.

    Replay the complete bounded inbox history including consent/revocations.
    The CLI is a synthetic-fixture harness, not a live authorization path.
    No persistence, sending, provider operations, or bookings occur.
    """
    if (not isinstance(access, WorkspaceAccess) or access.workspace_type != OWNER_TYPE
            or access.role != INTERNAL_OPERATOR or access.workspace_id != inbox.workspace_id):
        raise PermissionError("sales inbox not authorized for operator workspace")
    if isinstance(as_of, bool) or not isinstance(as_of, (float, int)) or not math.isfinite(as_of) or as_of < 0:
        raise ValueError("invalid sales replay time")
    faq = _approved_faq(approved_faq_context)
    ordered, duplicates = _validate_events(events, inbox, as_of)
    leads: dict[str, _Lead] = {}
    conversations: dict[str, _Conversation] = {}
    inbound_count = 0
    # Count distinct normalized inbound messages at each lead's latest timestamp.
    # The canonical sort key is deterministic but its opaque event ID is not
    # a provider sequence and cannot resolve equal-time ordering.
    latest_message_counts: dict[str, tuple[float, int]] = {}
    for event in ordered:
        lead_id = inbox.lead_id(event.payload["contact_id"])
        lead = leads.setdefault(lead_id, _Lead())
        if event.event_type == "sales.outreach_consent":
            if not event.payload["granted"]:
                lead.opted_out = True
                lead.consent_ref = None
            elif not lead.opted_out:
                lead.consent_ref = event.payload["evidence_ref"]
            continue
        inbound_count += 1
        prior_latest = latest_message_counts.get(lead_id)
        latest_message_counts[lead_id] = (
            (event.occurred_at, 1)
            if prior_latest is None or event.occurred_at > prior_latest[0]
            else (event.occurred_at, prior_latest[1] + 1)
        )
        conversation = conversations.setdefault(
            event.aggregate_id, _Conversation(ChatSession(session_id=event.aggregate_id, vertical=inbox.vertical), lead_id),
        )
        if _is_opt_out(event.payload["message"]):
            lead.opted_out = True
            lead.consent_ref = None
        if lead.opted_out:
            conversation.last_event = event
            conversation.draft = None
            continue
        _project_message(conversation, event, faq)

    # A contact can hold several conversations in the same inbox. Never stage
    # a follow-up for each independently; only the latest conversation can be
    # a candidate, and any unresolved handoff keeps outreach in human hands.
    latest_by_lead: dict[str, tuple[float, str, str]] = {}
    leads_with_handoff = set()
    for conversation_id, conversation in conversations.items():
        last = conversation.last_event
        assert last is not None
        pointer = (last.occurred_at, last.event_id, conversation_id)
        prior = latest_by_lead.get(conversation.lead_id)
        if prior is None or pointer > prior:
            latest_by_lead[conversation.lead_id] = pointer
        if conversation.handoff_reason:
            leads_with_handoff.add(conversation.lead_id)

    reviews = []
    for conversation_id, conversation in sorted(conversations.items()):
        lead = leads[conversation.lead_id]
        last = conversation.last_event
        assert last is not None
        within_window = as_of - last.occurred_at < _WINDOW_SECONDS
        ambiguous_latest = latest_message_counts[conversation.lead_id][1] > 1
        reason = (
            "opted_out" if lead.opted_out else "outside_review_window" if not within_window
            else "ambiguous_latest_message" if ambiguous_latest
            else "human_handoff" if conversation.lead_id in leads_with_handoff
            else "superseded_conversation" if latest_by_lead[conversation.lead_id][2] != conversation_id
            else "consent_missing" if not lead.consent_ref
            else "follow_up_too_soon" if as_of - last.occurred_at < _FOLLOWUP_MIN_SECONDS else None
        )
        draft = conversation.draft if not lead.opted_out and within_window and not ambiguous_latest else None
        receipt = _key(
            "sales_review", conversation_id, _token(last.payload["message_id"]), inbox.context_ref,
            draft or "", reason or "", lead.consent_ref or "",
        )
        handoff = (
            create_appointment_handoff(conversation.session)
            if conversation.handoff_reason and not lead.opted_out and not ambiguous_latest
            else None
        )
        reviews.append({
            "review_id": receipt, "lead_id": conversation.lead_id, "conversation_id": conversation_id,
            "source_event_id": last.event_id, "context_ref": inbox.context_ref,
            "draft": draft, "handoff_reason": conversation.handoff_reason if handoff else None,
            "handoff": {"lead_quality_score": handoff.lead_quality_score, "recommended_human_action": "review_and_confirm"} if handoff else None,
            "follow_up_draft": _FOLLOWUP if reason is None else None,
            "follow_up_blocker": reason, "consent_evidence_ref": lead.consent_ref,
            "qualification_confidence": conversation.session.confidence,
            "requires_human_review": True, "send_authorized": False,
        })
    return {
        "workspace_id": inbox.workspace_id, "channel": inbox.channel, "mode": "supervised_replay",
        "processed_inbound_events": inbound_count, "duplicate_deliveries": duplicates,
        "reviews": reviews, "provider_writes": False, "send_authorized": False,
    }
