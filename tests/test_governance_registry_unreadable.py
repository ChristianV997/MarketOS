"""An unreadable governance state file is left as found: no write may replace it."""
import pytest

from backend.governance.proposal import Proposal
from backend.governance.registry import GovernanceRegistry, GovernanceRegistryUnavailable


@pytest.mark.parametrize("content", [b"{not json", b"\xff\xfe", b"[]", b'{"proposals": {"p": {"status": "nope"}}}'])
def test_unreadable_file_is_never_overwritten(tmp_path, content):
    path = tmp_path / "governance.json"
    path.write_bytes(content)
    registry = GovernanceRegistry(path)

    assert registry.load_failed
    assert registry.list_proposals() == []
    with pytest.raises(GovernanceRegistryUnavailable):
        registry.save()
    assert path.read_bytes() == content


def test_register_is_refused_before_memory_changes(tmp_path):
    path = tmp_path / "governance.json"
    path.write_text("{not json")
    registry = GovernanceRegistry(path)
    proposal = Proposal.from_dict({"proposal_id": "p1", "workspace_id": "ws", "proposal_type": "t", "title": "x"})

    with pytest.raises(GovernanceRegistryUnavailable):
        registry.register_proposal(proposal)
    assert registry.get_proposal("p1") is None
    assert path.read_text() == "{not json"
