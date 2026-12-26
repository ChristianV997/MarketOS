# Isolated Browser Use worker dependency profile

The proposed Python 3.15 image upgrade is not compatible with the current
MarketOS runtime contract. The optional worker uses Python 3.12, matching
`.python-version`. It is intentionally a separate dependency environment:
Browser Use 0.13.6 pins OpenAI 2.16.0 while the main MarketOS API requires
OpenAI 3.x. Installing the full API requirements and then Browser Use can
downgrade core SDKs or leave an inconsistent environment. The worker installs
only its direct HTTP service dependencies plus the explicitly pinned Browser
Use build argument in **one** resolver operation, followed by `pip check`.

The main Dockerfile and root requirements are not changed by this worker
profile. The existing optional private Compose overlay remains opt-in and is
not enabled or deployed by this change. Token authentication and a caller
asserted approval state are not a canonical, independently verified execution
grant. The HTTP execution boundary therefore refuses every non-dry-run request before
constructing a worker, even when a caller supplies the shared token, approved
state and idempotency key. Keep live browsing disabled until the separate
authority boundary is implemented and reviewed. Passing health, import, and dry-run checks does not
establish live browser readiness, browser installation, domain containment,
or provider authority.

Validation on CPython 3.12 can use an isolated virtual environment and the
pinned dependency profile; dry-run planning must never launch the browser.
Actual Docker build, browser setup, and live operation require separate
verification and are not implied by dependency resolution.

## Security gate

The isolated Python 3.12 test environment resolved Browser Use 0.13.6 and the
four direct worker dependencies and passed `pip check` and local planning
tests. Dependency compatibility is not vulnerability clearance. A strict audit
using the repository-pinned pip-audit 2.10.1 against that environment returned
nonzero: the scanner reported 186 advisory findings (including repeated advisory
IDs) across five distributions: aiohttp 3.13.4, anyio 4.12.1, mcp 1.26.0, Pillow
12.2.0 and pypdf 6.10.2. Browser Use 0.13.6 pins each of these versions exactly.
The current worker profile is therefore **not security-cleared**; do not deploy
the optional image. Replacing those exact upstream pins requires review of a
compatible upstream Browser Use release, a fresh dependency audit, and
separate validation. No findings are waived by this compatibility amendment.

The independent **Browser Use Worker Security / audit-worker** workflow
resolves the Dockerfile's reviewed default Browser Use version with the worker
manifest in one Python 3.12 environment, runs `pip check`, then audits the
installed environment using `requirements-security.txt` in a separate
scanner environment and strict mode. A scanner or resolution failure fails
the job. It runs on pull requests and main pushes touching the worker profile,
sidecar, overlay, security requirements, Python version, or workflow itself.
It performs no browser execution or deployment. It is separate from the core
runtime audit and does not certify arbitrary Docker build-argument overrides
or change branch-protection settings. An independently green worker audit
on the exact proposed revision is required before reconsidering this draft.
