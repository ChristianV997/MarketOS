"""backend.identity.roles -- membership role policy for client-profile access.

Role ids are the TrustOS client-workspace roles (``client_viewer`` reads
client-safe material, ``internal_operator`` manages it). Anything else, including
a missing role, grants nothing.
"""
from __future__ import annotations

from collections.abc import Mapping

CLIENT_VIEWER = "client_viewer"
INTERNAL_OPERATOR = "internal_operator"
ROLES = (CLIENT_VIEWER, INTERNAL_OPERATOR)

PROFILE_READ = "client_profile:read"
PROFILE_CREATE = "client_profile:create"
PROFILE_UPDATE = "client_profile:update"
CREDENTIAL_WRITE = "setup_credential:write"
CREDENTIAL_TEST = "setup_credential:test"
# The canonical event spine is internal operator evidence; client viewers never read or write it. The read
# permission also covers every other operator read: dashboard, runtime, discovery, governance and planning data.
CANONICAL_EVENT_READ = "canonical_event:read"
CANONICAL_EVENT_WRITE = "canonical_event:write"
# Operator runtime controls: manual cycles, background runner pause/resume, global kill-switch.
RUNTIME_CONTROL_WRITE = "runtime_control:write"
# Commerce execution: cycles, publishing, and Postiz analytics reconciliation (outbound calls and feedback writes).
COMMERCE_EXECUTION_WRITE = "commerce_execution:write"
EVENT_STREAM_READ = "event_stream:read"
# Intelligence runs: one permission per domain, so a grant covers only its own routes. A run persists analysis
# state or reads internal evidence. INTELLIGENCE_RUN also covers discovery, governance, planning, optimization and
# service-module runs; a service run can request supplier quotes or ads where an operator turned dry-run off.
INTELLIGENCE_RUN = "intelligence:run"
CREATIVE_INTELLIGENCE_RUN = "creative_intelligence:run"
COMMERCIAL_INTELLIGENCE_RUN = "commercial_intelligence:run"

ROLE_PERMISSIONS: Mapping[str, frozenset[str]] = {
    CLIENT_VIEWER: frozenset({PROFILE_READ}),
    INTERNAL_OPERATOR: frozenset(
        {
            PROFILE_READ,
            PROFILE_CREATE,
            PROFILE_UPDATE,
            CREDENTIAL_WRITE,
            CREDENTIAL_TEST,
            CANONICAL_EVENT_READ,
            CANONICAL_EVENT_WRITE,
            RUNTIME_CONTROL_WRITE,
            COMMERCE_EXECUTION_WRITE,
            EVENT_STREAM_READ,
            INTELLIGENCE_RUN,
            CREATIVE_INTELLIGENCE_RUN,
            COMMERCIAL_INTELLIGENCE_RUN,
        }
    ),
}


def role_grants(role: object, permission: str) -> bool:
    return isinstance(role, str) and permission in ROLE_PERMISSIONS.get(role, frozenset())
