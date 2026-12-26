"""Normalized sales replay and CLI fixture integration."""
from dataclasses import asdict, replace
import json

import pytest

from backend.contracts.events import Event
from backend.identity.roles import CLIENT_VIEWER, INTERNAL_OPERATOR
from backend.identity.workspaces import WorkspaceAccess
from marketos import cli
from services.sales_automation import PilotInbox, replay_supervised_inbox

INBOX = PilotInbox("ws-a", "inbox-a", "whatsapp", "car_sales", "faq-v1")
ACCESS = WorkspaceAccess("fixture", "operator", "ws-a", "internal", "Fixture operator", INTERNAL_OPERATOR)
FAQ = {"What are your opening hours?": "Our showroom is open Monday through Friday."}
AS_OF = 20_000


def event(n, *, contact="lead-a", conversation="conv-a", message="I want to buy", ts=100,
          consent=None, inbox=INBOX, message_id=None):
    payload = {"inbox_id": inbox.inbox_id, "channel": inbox.channel,
               "contact_id": contact, "conversation_id": conversation}
    if consent is None:
        event_type, source = "sales.inbound_message", "chatwoot"
        payload.update(message=message, direction="incoming", message_id=message_id or f"message-{n}")
    else:
        event_type, source = "sales.outreach_consent", "marketos.operator"
        payload.update(granted=consent, evidence_ref=f"receipt-{n}")
    return Event(f"event-{n}", inbox.workspace_id, "sales_conversation",
                 inbox.conversation_id(contact, conversation), event_type, 1, ts, source=source, payload=payload)


def replay(events, **kwargs):
    return replay_supervised_inbox(
        events, access=kwargs.get("access", ACCESS), inbox=kwargs.get("inbox", INBOX),
        approved_faq_context=kwargs.get("faq", FAQ), as_of=kwargs.get("as_of", AS_OF),
    )


def test_equivalent_webhook_retries_and_reordered_replay_do_not_duplicate_qualification():
    consent = event("consent", consent=True, ts=20)
    inbound = event("1", ts=100)
    wrapper = replace(inbound, event_id="event-wrapper")
    result = replay([wrapper, inbound, consent, inbound])
    assert result == replay([consent, inbound, inbound, wrapper])
    assert result["processed_inbound_events"] == 1
    assert result["duplicate_deliveries"] == 2
    assert len(result["reviews"]) == 1
    review = result["reviews"][0]
    assert review["review_id"] == replay([inbound, consent])["reviews"][0]["review_id"]
    assert review["qualification_confidence"] == .4
    assert review["follow_up_draft"]
    assert review["consent_evidence_ref"] == "receipt-consent"
    assert not review["send_authorized"]
    assert not result["provider_writes"]


@pytest.mark.parametrize("access", [replace(ACCESS, role=CLIENT_VIEWER), replace(ACCESS, workspace_id="ws-b"),
                                     replace(ACCESS, workspace_type="client_service")])
def test_unauthorized_membership_fails_closed(access):
    with pytest.raises(PermissionError):
        replay([event("1")], access=access)


@pytest.mark.parametrize("tampered", [
    lambda e: replace(e, workspace_id="ws-b"),
    lambda e: replace(e, aggregate_id="unbound"),
    lambda e: replace(e, payload={**e.payload, "inbox_id": "other-inbox"}),
    lambda e: replace(e, payload={**e.payload, "direction": "outgoing"}),
    lambda e: replace(e, payload={**e.payload, "private": True}),
    lambda e: replace(e, payload={**e.payload, "live_authority": True}),
    lambda e: replace(e, occurred_at=AS_OF + 1),
])
def test_wrong_workspace_channel_direction_identity_or_authority_rejected(tampered):
    with pytest.raises(ValueError):
        replay([event("good"), tampered(event("bad"))])


def test_conflicting_event_or_provider_message_identity_is_not_a_duplicate():
    inbound = event("1")
    with pytest.raises(ValueError, match="conflicting sales event"):
        replay([inbound, replace(inbound, payload={**inbound.payload, "message": "different"})])
    with pytest.raises(ValueError, match="conflicting provider message"):
        replay([inbound, event("2", message_id=inbound.payload["message_id"], message="different")])


def test_opt_out_suppresses_prior_drafts_and_new_conversations_for_same_contact():
    consent = event("consent", consent=True, ts=20)
    initial = event("1", conversation="conv-a", ts=100)
    stopped = event("2", conversation="conv-b", message="Please unsubscribe me", ts=200)
    later = event("3", conversation="conv-c", message="Hi", ts=300)
    regrant = event("new-consent", consent=True, ts=400)
    result = replay([initial, later, regrant, stopped, consent, event("other", contact="other", conversation="conv-other")])
    same_lead = [review for review in result["reviews"] if review["lead_id"] == INBOX.lead_id("lead-a")]
    assert len(same_lead) == 3
    for review in same_lead:
        assert review["draft"] is None and review["follow_up_draft"] is None
        assert review["follow_up_blocker"] == "opted_out"
        assert review["consent_evidence_ref"] is None
    other = [review for review in result["reviews"] if review["lead_id"] == INBOX.lead_id("other")][0]
    assert other["draft"] and other["follow_up_blocker"] == "consent_missing"


def test_consent_missing_or_expired_window_no_followup_and_inbound_cannot_self_grant():
    inbound = event("1")
    injected = replace(inbound, payload={**inbound.payload, "granted": True, "evidence_ref": "fake"})
    assert replay([injected])["reviews"][0]["follow_up_blocker"] == "consent_missing"
    consent = event("consent", consent=True, ts=20)
    expired = replay([inbound, consent], as_of=100 + 86400)["reviews"][0]
    assert expired["draft"] is None and expired["follow_up_draft"] is None
    assert expired["follow_up_blocker"] == "outside_review_window"
    assert replay([inbound, consent], as_of=200)["reviews"][0]["follow_up_blocker"] == "follow_up_too_soon"
    with pytest.raises(ValueError, match="outreach consent"):
        replay([inbound, replace(consent, source="chatwoot")])


@pytest.mark.parametrize("message", ["What is your price?", "Is this available?", "¿Cuál es el precio?", "Do you offer shipping?"])
def test_unknown_commercial_terms_handed_off_even_if_faq_includes_a_price(message):
    result = replay([event("1", message=message)], faq={message: "Unverified $10"})
    review = result["reviews"][0]
    assert review["handoff_reason"] == "commercial_terms_require_verification"
    assert review["handoff"]["recommended_human_action"] == "review_and_confirm"
    assert "Unverified" not in review["draft"]
    assert review["follow_up_draft"] is None


def test_approved_context_only_and_unknown_question_human_review():
    allowed = replay([event("1", message="What are your opening hours?")])["reviews"][0]
    assert allowed["draft"] == FAQ["What are your opening hours?"]
    unknown = replay([event("1", message="What are your hours yesterday?")])["reviews"][0]
    assert unknown["handoff_reason"] == "no_approved_answer"
    assert unknown["draft"] != allowed["draft"]


def test_cli_uses_canonical_events_and_real_service_replay(tmp_path, capsys):
    fixture = tmp_path / "sales-fixture.json"
    fixture.write_text(json.dumps({"inbox": asdict(INBOX), "as_of": AS_OF, "approved_faq_context": FAQ,
                                  "events": [event("1").to_dict(), event("1").to_dict()]}), encoding="utf-8")
    assert cli.main(["services", "sales-bot-replay", "--fixture", str(fixture)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["evidence"] == "synthetic_fixture_only"
    assert result["duplicate_deliveries"] == 1
    assert result["reviews"][0]["send_authorized"] is False


def test_single_followup_per_lead_and_unresolved_handoff_blocks_all():
    consent = event("consent", consent=True, ts=20)
    earlier = event("1", conversation="conv-a", ts=100)
    latest = event("2", conversation="conv-b", ts=200)
    reviews = replay([consent, earlier, latest])["reviews"]
    assert sum(bool(review["follow_up_draft"]) for review in reviews) == 1
    assert {review["follow_up_blocker"] for review in reviews} == {None, "superseded_conversation"}
    handoff = event("3", conversation="conv-c", message="Is this available?", ts=300)
    assert all(review["follow_up_blocker"] == "human_handoff"
               for review in replay([consent, earlier, latest, handoff])["reviews"])
