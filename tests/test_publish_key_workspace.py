"""The duplicate key sent to the publishing provider is separate for each workspace."""
from backend.commerce.contracts import CreativeBundle
from backend.commerce.loop import CommerceLoop


class _Publisher:
    def __init__(self):
        self.keys = []

    def publish_bundle(self, bundle, *, context):
        self.keys.append(context.idempotency_key)
        return {}


def test_two_workspaces_with_one_creative_id_get_different_keys():
    publisher = _Publisher()
    CommerceLoop().publish_creatives(
        [CreativeBundle(creative_id="c1", workspace=w) for w in ("ws_a", "ws_b")], publisher=publisher)

    assert len(set(publisher.keys)) == 2
