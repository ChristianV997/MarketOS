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

It reads the repository's `state/state.db` by default through DuckDB's read-only
connection. For service installations, the operator may supply an absolute
database path with CLI `--state-path` or `STATE_PATH` (CLI takes precedence).
Relative paths resolve against the repository (or `MARKETOS_STATE_ROOT` /
`MARKETOS_ROOT` when set), and `..` components are rejected.
Absolute paths may be outside the repository. Symlink and junction
components are rejected; use the canonical absolute path for such installations.
HTTP requests cannot select a file path. Missing state, empty event logs, malformed drift data, or
unavailable optional tables render bounded empty/unavailable states rather than
raw exceptions.

To display the generated drift summary, write it inside the trusted state
directory rather than the repository root:

```powershell
python scripts/drift_report.py --state-path state/state.db --out state/drift_report.json
python scripts/run_operator_dashboard.py
```

For the repository's own state the dashboard reads the repository-root
`drift_report.json` first, then `state/drift_report.json` (which is tracked in
git, so remove or regenerate it before trusting it). For a state file elsewhere
it reads the report alongside that file, then the repository-root one.
The dashboard resolves its default repository root from the checked-out module, so
the launcher can be run from another shell directory without changing which
state file is trusted.

The view preserves the local operator dashboard's useful read-side surfaces:
KPI values, ROAS/error/uncertainty/cost SVG charts, regime/trend rows, causal
edges, drift status/summary, regime counts, average absolute prediction error,
ROAS moving average, bounded event-window selection, system metadata, latest
events, and timed/manual refresh. Missing optional tables degrade independently
so one unavailable panel does not hide the remaining read-side views.
Values are HTML-escaped; no raw database error or arbitrary file content is
reflected. Host validation, a strict Content-Security-Policy, and a no-referrer
response policy further constrain the local surface. It is not authentication,
tenant isolation, launch authorization, or commercial validation. Use it only
on the local operator machine.

The former Streamlit dependency is no longer in any shipped Python manifest.
The legacy Streamlit source remains in the tree, but its dependency is not
installed by the core, test, Docker, or CI profiles and it is no longer tested;
installing `streamlit` by hand also brings back the advisory this split removes.
CI strictly audits the core/test and optional-agent environments.
The separate optional OSS profile is outside this split and still requires its
own strict audit before release. No advisory is ignored or waived. Manual and
timed refresh retain the selected event window. The session cookie is renewed on
each authorized view and lapses after one idle hour.
