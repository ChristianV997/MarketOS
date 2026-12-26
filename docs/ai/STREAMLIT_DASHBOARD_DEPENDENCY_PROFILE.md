# Streamlit Dashboard Dependency Profile

The Streamlit dashboard is an operator-only, read-only view implemented by
`backend/monitoring/streamlit_dashboard.py`. It is not part of the core API,
Docker image, or blocking Python test profile.

## Install path

Use the explicit optional profile only in a disposable or operator environment:

```powershell
python -m pip install -r requirements-dashboard.txt
streamlit run backend/monitoring/streamlit_dashboard.py
```

The profile includes `requirements.txt` and pins `streamlit==1.69.0` for
reproducible resolution. It is intentionally not included by
`requirements-test.txt` or the production `Dockerfile`.

## Security status

This profile is **blocked**, not security-cleared, while its resolved Pillow
dependency fails the repository's strict `pip-audit --local --strict` check.
PyPI currently lists Pillow `13.0.0` as latest; Pillow `13.1.0` is not
available. No ignore rule, advisory waiver, or vulnerable-version exception is
allowed. The CI dependency-audit job installs and audits this profile as a
separate shipped profile and remains nonzero while the finding exists.

The core API, Docker, and blocking test profiles do not install Streamlit and
therefore do not inherit this optional dashboard dependency. Moving the
dependency out of those profiles is separation, not proof that the dashboard
profile is safe to deploy.

## Release gate

An operator may use the dashboard profile only after a future upstream Pillow
release makes the profile's strict audit pass. Until then, treat the dashboard
as unavailable for production or user-facing deployment.
