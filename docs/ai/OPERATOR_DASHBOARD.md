# Local Operator Dashboard

MarketOS ships a local, read-only operator dashboard at:

```powershell
python scripts/run_operator_dashboard.py
```

The server binds only to `127.0.0.1`, chooses an ephemeral port by default,
and prints a per-process random session-token URL. The first request exchanges
that nonce for a strict, same-origin HTTP-only cookie; the page removes the
bootstrap query from browser history, and every subsequent page request
requires the cookie. Responses set `Referrer-Policy: no-referrer`. The server
has no POST/PUT/DELETE routes, provider calls, action buttons, persistence
writes, or FastAPI/public-network mount.

It reads only the repository's trusted `state/state.db` path through DuckDB's
read-only connection. A CLI `--state-path` or `STATE_PATH` value that does not
resolve exactly to that repository path is rejected, and HTTP requests cannot
select a file path. Missing state, empty event logs, malformed drift data, or
unavailable optional tables render bounded empty/unavailable states rather than
raw exceptions.

The view preserves the local operator dashboard's useful read-side surfaces:
KPI values, ROAS/error/uncertainty/cost SVG charts, regime/trend rows, causal
edges, drift status, system metadata, latest events, and timed/manual refresh.
Values are HTML-escaped; no raw database error or arbitrary file content is
reflected. It is not authentication, tenant isolation, launch authorization,
or commercial validation. Use it only on the local operator machine.

The former Streamlit dependency is no longer in any shipped Python manifest.
The legacy Streamlit source remains untouched for the separate dashboard
hardening owner, but it is not installed by the core, test, Docker, or CI
profiles. CI strictly audits the actual shipped core and optional-agent
profiles; no advisory is ignored or waived.
