# WebSocket live isolation (stacked on #475)

`PubSubBroker.subscribe_workspace` creates a bounded, independent live queue per
server-resolved `WorkspaceAccess`. The stream never drains the legacy global
queue or reads global replay. On overflow it closes with 1013 rather than silently
skipping events. Disconnect and failed accept both release the subscription.

Trusted server producers may pass a resolved `WorkspaceAccess` as the explicit
`workspace_access` keyword to `publish`. Payload tags are not authority: an
unscoped publication is never sent to a scoped socket, and a scoped publication
overwrites a conflicting payload tag. No existing producer is automatically
promoted to scoped publication. Do not pass a request selector or construct access
from a payload; resolve and authorize it server-side first.

The #475 foundation document's payload-based description is superseded by this
contract. Update that paragraph during owner coordination with #474/#476, which
also touch the shared foundation document. This change does not wire identity
providers, add replay, or enable any external action.
