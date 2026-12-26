"""Synthetic signed Chatwoot input exercised through the existing inbox and CLI."""
import hashlib
import hmac
import json
from dataclasses import asdict, replace
from pathlib import Path

import pytest

from backend.identity.roles import INTERNAL_OPERATOR
from backend.identity.workspaces import WorkspaceAccess
from marketos import cli
from services.sales_automation import (
    ChatwootInboxBinding, ChatwootIngressError, PilotInbox, normalize_signed_chatwoot_inbound,
    replay_supervised_inbox,
)

NOW = 1_800_000_000
SIGNING = bytes(range(32))
IDENTITY = bytes(reversed(range(32)))
INBOX = PilotInbox("workspace-a", "primary-whatsapp", "whatsapp", "car_sales", "faq-v1")
BINDING = ChatwootInboxBinding(INBOX, "chatwoot-instance-a", "11", "12")
ACCESS = WorkspaceAccess("fixture", "operator", INBOX.workspace_id, "internal", "Fixture operator", INTERNAL_OPERATOR)
FAQ = {"What are your opening hours?": "Our showroom is open Monday through Friday."}


def payload(*, content="I want to buy", conversation_id=13, contact_id=14, message_id=15):
    return {
        "event": "message_created", "id": message_id, "content": content,
        "message_type": "incoming", "private": False, "content_type": "text",
        "created_at": NOW - 10, "source_id": "+15551234567",
        "account": {"id": 11, "name": "Example Company"},
        "inbox": {"id": 12, "name": "Example Inbox"},
        "sender": {"type": "contact", "id": contact_id, "name": "Example Contact",
                   "email": "fixture@example.test", "phone_number": "+15551234567"},
        "conversation": {
            "id": conversation_id, "inbox_id": 12, "account": {"id": 11},
            "channel": "Channel::Whatsapp",
            "contact_inbox": {"contact_id": contact_id, "inbox_id": 12, "source_id": "+15551234567"},
            "messages": [{"id": 99, "content": "Nested snapshot must never be imported."}],
        },
    }


def signed(body, *, timestamp=NOW, key=SIGNING, delivery="example-delivery"):
    if isinstance(body, dict):
        body = json.dumps(body, ensure_ascii=False, indent=2).encode("utf-8")
    signature = hmac.new(key, str(timestamp).encode("ascii") + b"." + body, hashlib.sha256).hexdigest()
    headers = {"X-Chatwoot-Timestamp": str(timestamp), "X-Chatwoot-Signature": "sha256=" + signature,
               "X-Chatwoot-Delivery": delivery}
    return body, headers


def normalize(body, headers, *, binding=BINDING, now=NOW, identity=IDENTITY, signing=SIGNING):
    return normalize_signed_chatwoot_inbound(
        body, headers, binding=binding, signing_material=signing, identity_material=identity, now=now,
    )


def replay(events, *, as_of=NOW):
    return replay_supervised_inbox(events, access=ACCESS, inbox=INBOX, approved_faq_context=FAQ, as_of=as_of)


def test_verified_body_normalizes_to_same_canonical_pilot_and_correlation():
    event = normalize(*signed(payload(content="What are your opening hours?")))
    assert event.event_type == "sales.inbound_message"
    assert event.workspace_id == INBOX.workspace_id
    assert event.correlation_id == event.aggregate_id
    assert event.metadata["provider_signature_verified"] is True
    review = replay([event])["reviews"][0]
    assert review["lead_id"] == event.actor
    assert review["conversation_id"] == event.correlation_id
    assert review["draft"] == FAQ["What are your opening hours?"]
    assert review["follow_up_blocker"] == "consent_missing"
    assert review["send_authorized"] is False


def test_v418_contact_webhook_without_push_type_is_bound_and_signed():
    # Chatwoot v4.18.0 Contact#webhook_data includes account, not type.
    message = payload(content="What are your opening hours?")
    sender = message["sender"]
    del sender["type"]
    sender["account"] = {"id": 11, "name": "Example Company"}
    body, headers = signed(message)
    event = normalize(body, headers)
    assert replay([event])["reviews"][0]["draft"] == FAQ["What are your opening hours?"]
    with pytest.raises(ChatwootIngressError, match="invalid_signature"):
        normalize(body + b" ", headers)


@pytest.mark.parametrize("sender", [
    {"id": 14},  # Untyped without contact webhook account evidence.
    {"id": 14, "account": {"id": 21}},
    {"id": 21, "account": {"id": 11}},
    {"id": 14, "account": {"id": 11}, "type": "user"},
    {"id": 14, "account": {"id": 11}, "type": None},
])
def test_untyped_contact_shape_does_not_relax_sender_scope(sender):
    message = payload()
    message["sender"] = sender
    with pytest.raises(ChatwootIngressError):
        normalize(*signed(message))


def test_signature_requires_exact_raw_bytes_freshness_and_nonduplicated_headers():
    body, headers = signed(payload(content="¿Cuál es el precio?"))
    assert normalize(body, headers).payload["message"] == "¿Cuál es el precio?"
    with pytest.raises(ChatwootIngressError, match="invalid_signature"):
        normalize(body + b" ", headers)
    with pytest.raises(ChatwootIngressError, match="invalid_signature"):
        normalize(*signed(payload(), key=b"x" * 32))
    with pytest.raises(ChatwootIngressError, match="signature_timestamp_outside_window"):
        normalize(*signed(payload(), timestamp=NOW - 301))
    with pytest.raises(ChatwootIngressError, match="signature_timestamp_outside_window"):
        normalize(*signed(payload(), timestamp=NOW + 61))
    duplicate = list(headers.items()) + [("x-chatwoot-signature", headers["X-Chatwoot-Signature"])]
    with pytest.raises(ChatwootIngressError, match="invalid_signature_headers"):
        normalize(body, duplicate)
    with pytest.raises(ChatwootIngressError, match="invalid_signature_headers"):
        normalize(body, {})
    with pytest.raises(ChatwootIngressError, match="identity_material_unavailable"):
        normalize(body, headers, identity=SIGNING)


@pytest.mark.parametrize("mutate,reason", [
    (lambda p: p["account"].update(id=21), "tenant_scope_mismatch"),
    (lambda p: p["inbox"].update(id=21), "tenant_scope_mismatch"),
    (lambda p: p["conversation"].update(inbox_id=21), "tenant_scope_mismatch"),
    (lambda p: p["conversation"]["account"].update(id=21), "tenant_scope_mismatch"),
    (lambda p: p["conversation"]["contact_inbox"].update(inbox_id=21), "tenant_scope_mismatch"),
    (lambda p: p["conversation"].update(channel="Channel::Telegram"), "channel_scope_mismatch"),
    (lambda p: p["conversation"].update(channel="Channel::Email"), "channel_scope_mismatch"),
    (lambda p: p["sender"].update(type="user"), "sender_scope_mismatch"),
    (lambda p: p["sender"].update(id=21), "sender_scope_mismatch"),
    (lambda p: p.update(message_type="outgoing"), "not_public_inbound_message"),
    (lambda p: p.update(message_type=False), "not_public_inbound_message"),
    (lambda p: p.update(private=True), "not_public_inbound_message"),
    (lambda p: p.pop("private"), "not_public_inbound_message"),
    (lambda p: p.update(event="message_updated"), "unsupported_event"),
    (lambda p: p.update(content_type="incoming_email"), "unsupported_message_content"),
    (lambda p: p.update(attachments=[{"file_type": "image"}]), "unsupported_message_content"),
    (lambda p: p.update(created_at=NOW + 1), "invalid_message_timestamp"),
    (lambda p: p.update(content="a" * 4001), "invalid_message_text"),
])
def test_signed_but_wrong_scope_or_unsupported_schema_rejected(mutate, reason):
    message = payload()
    mutate(message)
    with pytest.raises(ChatwootIngressError, match=reason):
        normalize(*signed(message))


@pytest.mark.parametrize("channel,provider_channel", [
    ("whatsapp", "Channel::Whatsapp"), ("instagram", "Channel::Instagram"),
    ("messenger", "Channel::FacebookPage"), ("email", "Channel::Email"),
    ("webchat", "Channel::WebWidget"),
])
def test_allowlisted_channel_map_is_bound(channel, provider_channel):
    binding = replace(BINDING, inbox=replace(INBOX, channel=channel))
    message = payload()
    message["conversation"]["channel"] = provider_channel
    assert normalize(*signed(message), binding=binding).payload["channel"] == channel


def test_duplicate_delivery_or_changed_snapshot_does_not_double_count_and_conflict_fails_closed():
    original = payload(content="My email is first@example.test")
    first = normalize(*signed(original))
    original["conversation"]["messages"] = [{"id": 200, "content": "Different latest snapshot"}]
    retry = normalize(*signed(original, timestamp=NOW + 1, delivery="another"), now=NOW + 1)
    assert first.canonical_json() == retry.canonical_json()
    result = replay([first, retry], as_of=NOW + 1)
    assert result["processed_inbound_events"] == 1
    assert result["duplicate_deliveries"] == 1
    second = normalize(*signed(payload(content="My email is second@example.test")))
    assert first.payload["message"] == second.payload["message"]
    assert first.event_id == second.event_id
    with pytest.raises(ValueError, match="conflicting sales event identity"):
        replay([first, second])
    same_conversation_other_lead = normalize(*signed(payload(contact_id=22, message_id=16)))
    with pytest.raises(ValueError, match="conflicting sales conversation contact"):
        replay([first, same_conversation_other_lead])


def test_scope_pseudonyms_and_pii_minimization_keep_opaque_stable_lineage():
    p = payload(content="I want to buy. Email fixture@example.test and phone +1 (555) 123-4567. https://example.test/private")
    one = normalize(*signed(p))
    other_conversation = normalize(*signed(payload(conversation_id=25, message_id=26)))
    assert one.actor == other_conversation.actor and one.aggregate_id != other_conversation.aggregate_id
    assert one.actor == INBOX.lead_id(BINDING.contact_alias(14, identity_material=IDENTITY))
    assert one.aggregate_id == INBOX.conversation_id(
        BINDING.contact_alias(14, identity_material=IDENTITY),
        BINDING.conversation_alias(13, identity_material=IDENTITY),
    )
    external = replace(BINDING, inbox=replace(INBOX, workspace_id="workspace-b"))
    other = normalize(*signed(p), binding=external)
    assert one.actor != other.actor and one.event_id != other.event_id
    raw = one.canonical_json()
    for removed in ("Example Contact", "fixture@example.test", "+15551234567", "+1 (555)",
                    "https://example.test/private", "Nested snapshot", "Example Company"):
        assert removed not in raw
    assert one.payload["message"].endswith("[link omitted]")


def test_duplicate_json_oversize_and_missing_timestamp_fail_closed():
    with pytest.raises(ChatwootIngressError, match="ambiguous_json"):
        normalize(*signed(b'{"event":"message_created","event":"message_updated"}'))
    with pytest.raises(ChatwootIngressError, match="invalid_body_size"):
        normalize(*signed(b"x" * (128 * 1024 + 1)))
    malformed = payload()
    malformed["created_at"] = "2026-01-01T01:00:00"
    with pytest.raises(ChatwootIngressError, match="invalid_message_timestamp"):
        normalize(*signed(malformed))


def test_provider_message_time_not_delivery_time_controls_review_window():
    old = payload()
    old["created_at"] = NOW - 86400
    event = normalize(*signed(old))
    assert event.occurred_at == NOW - 86400
    assert replay([event])["reviews"][0]["follow_up_blocker"] == "outside_review_window"
    assert replay([event])["reviews"][0]["draft"] is None


def test_cli_runs_signed_synthetic_fixture_to_supervised_inbox(tmp_path, capsys):
    body, headers = signed(payload(content="What are your opening hours?"))
    fixture = tmp_path / "signed-sales.json"
    binding = asdict(BINDING)
    binding.pop("inbox")
    fixture.write_text(json.dumps({
        "inbox": asdict(INBOX), "chatwoot_binding": binding, "as_of": NOW,
        "approved_faq_context": FAQ,
        "signed_deliveries": [
            {"raw_body": body.decode("utf-8"), "headers": headers, "received_at": NOW},
            {"raw_body": body.decode("utf-8"), "headers": headers, "received_at": NOW},
        ],
    }), encoding="utf-8")
    assert cli.main(["services", "sales-bot-replay", "--fixture", str(fixture)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["evidence"] == "synthetic_signed_fixture_only"
    assert result["duplicate_deliveries"] == 1
    assert result["reviews"][0]["draft"] == FAQ["What are your opening hours?"]
    assert result["send_authorized"] is False


def test_checked_in_signed_fixture_is_executable(capsys):
    path = Path(__file__).parent / "fixtures" / "signed_chatwoot_replay.json"
    assert cli.main(["services", "sales-bot-replay", "--fixture", str(path)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["evidence"] == "synthetic_signed_fixture_only"
    assert result["processed_inbound_events"] == 1
    assert result["duplicate_deliveries"] == 1
    assert result["reviews"][0]["draft"] == FAQ["What are your opening hours?"]
    assert result["reviews"][0]["send_authorized"] is False


def consent_for(event, *, ts, event_id):
    from backend.contracts.events import Event
    scope = {key: event.payload[key] for key in ("inbox_id", "channel", "contact_id", "conversation_id")}
    return Event(
        event_id, event.workspace_id, "sales_conversation", event.aggregate_id,
        "sales.outreach_consent", 1, ts, source="marketos.operator",
        payload={**scope, "granted": True, "evidence_ref": event_id},
    )


@pytest.mark.parametrize("message", [
    "STOP ALL", "stopall", "STOP ALL please!", "ＳＴＯＰ ＡＬＬ",
    "unsubscribe all", "Remove me.", "¡No más mensajes!", "Cancelar suscripción",
    "please don't message me again", "Please don’t message me again!",
    "Do not message me", "Don't text me anymore", "Please do not send me any more messages",
    "stop emailing me", "please stop emailing me", "do not send me any more emails",
])
def test_signed_optout_command_suppresses_all_contact_conversations_and_regrant(message):
    first = normalize(*signed(payload(message_id=15)))
    opted_out = normalize(*signed(payload(content=message, conversation_id=16, message_id=17)))
    further = normalize(*signed(payload(content="Hi", conversation_id=18, message_id=19)))
    consent = consent_for(first, ts=NOW-100, event_id="consent-before")
    regrant = consent_for(further, ts=NOW+100, event_id="consent-after")
    result = replay([further, consent, opted_out, first, regrant, opted_out], as_of=NOW + 7200)
    assert result["duplicate_deliveries"] == 1
    assert len(result["reviews"]) == 3
    for review in result["reviews"]:
        assert review["draft"] is None and review["follow_up_draft"] is None
        assert review["follow_up_blocker"] == "opted_out"
        assert review["consent_evidence_ref"] is None
        assert review["send_authorized"] is False


def test_signed_noncommand_statement_preserves_ordinary_review():
    event = normalize(*signed(payload(content="I want to stop all the noise in my car")))
    consent = consent_for(event, ts=NOW-100, event_id="consent-before")
    review = replay([event, consent], as_of=NOW+7200)["reviews"][0]
    assert review["follow_up_blocker"] is None
    assert review["follow_up_draft"]
    assert not review["send_authorized"]


@pytest.mark.parametrize("message", [
    "please don't message me again", "please don't email me again",
    "Please don’t email me again!", "STOP ALL, please!",
])
def test_reported_optout_revokes_prior_consent_and_blocks_followup(message):
    first_payload = payload(message_id=15)
    first_payload["created_at"] = NOW - 11
    first = normalize(*signed(first_payload))
    consent = consent_for(first, ts=NOW - 100, event_id="prior-consent")
    assert replay([first, consent], as_of=NOW + 7200)["reviews"][0]["follow_up_draft"]
    stopped = normalize(*signed(payload(content=message, message_id=16)))
    later_payload = payload(content="What are your opening hours?", conversation_id=18, message_id=19)
    later_payload["created_at"] = NOW - 1
    later = normalize(*signed(later_payload))
    regrant = consent_for(later, ts=NOW + 100, event_id="later-consent")
    reviews = replay([stopped, consent, first, later, regrant], as_of=NOW + 7200)["reviews"]
    assert len(reviews) == 2
    for review in reviews:
        assert review["follow_up_blocker"] == "opted_out"
        assert review["consent_evidence_ref"] is None
        assert review["draft"] is None and review["follow_up_draft"] is None
        assert review["handoff"] is None
        assert review["send_authorized"] is False


@pytest.mark.parametrize("other_conversation", [13, 18])
@pytest.mark.parametrize("first_content", ["What are your opening hours?", "What is the price?"])
def test_equal_latest_signed_timestamps_are_not_ordered_by_keyed_alias(other_conversation, first_content):
    first = normalize(*signed(payload(content=first_content, message_id=15)))
    second = normalize(*signed(payload(content="I want to buy", conversation_id=other_conversation, message_id=18)))
    consent = consent_for(first, ts=NOW-100, event_id="prior-consent")
    as_of = NOW+7200
    result = replay([second, first, consent, first], as_of=as_of)
    assert result == replay([consent, first, second, first], as_of=as_of)
    assert result["processed_inbound_events"] == 2
    assert result["duplicate_deliveries"] == 1
    # In the cross-thread case the opaque HMAC alias of the earlier numeric ID
    # sorts after the newer numeric ID. Neither is chronological evidence.
    assert first.event_id > second.event_id
    for review in result["reviews"]:
        assert review["follow_up_blocker"] == "ambiguous_latest_message"
        assert review["draft"] is None and review["follow_up_draft"] is None and review["handoff"] is None
        assert review["send_authorized"] is False


def test_later_unique_signed_message_clears_latest_tie_but_not_sticky_optout():
    first = normalize(*signed(payload(content="What are your opening hours?", message_id=15)))
    second = normalize(*signed(payload(content="I want to buy", conversation_id=18, message_id=18)))
    newer = payload(content="What are your opening hours?", conversation_id=19, message_id=19)
    newer["created_at"] = NOW-1
    latest = normalize(*signed(newer))
    consent = consent_for(first, ts=NOW-100, event_id="prior-consent")
    as_of = NOW+7200
    result = replay([first, second, latest, latest, consent], as_of=as_of)
    review = next(row for row in result["reviews"] if row["conversation_id"] == latest.aggregate_id)
    assert result["duplicate_deliveries"] == 1
    assert review["draft"] == FAQ["What are your opening hours?"]
    assert review["follow_up_blocker"] is None and review["follow_up_draft"]
    assert sum(bool(row["follow_up_draft"]) for row in result["reviews"]) == 1
    optout = normalize(*signed(payload(content="STOP ALL", conversation_id=18, message_id=20)))
    result = replay([first, second, latest, consent, optout], as_of=as_of)
    for row in result["reviews"]:
        assert row["follow_up_blocker"] == "opted_out"
        assert not row["draft"] and not row["follow_up_draft"] and not row["handoff"]
