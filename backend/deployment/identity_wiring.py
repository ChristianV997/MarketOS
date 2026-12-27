"""backend.deployment.identity_wiring -- opt-in deployment wiring for the identity providers.

``configure_identity(app)`` installs a real token verifier and workspace
repository only when the whole configuration is valid. Anything else leaves the
503 defaults in ``backend.identity.http`` in place, so a missing or wrong
setting can never produce anonymous access.

Settings (all required; see docs/IDENTITY_DEPLOYMENT.md):

* ``MARKETOS_IDENTITY_ISSUER``              exact ``iss`` of the session tokens
* ``MARKETOS_IDENTITY_AUTHORIZED_PARTIES``  comma-separated origins allowed in ``azp``
* ``MARKETOS_IDENTITY_JWKS_FILE``           absolute path of the issuer's *public* JWKS
* ``DATABASE_URL``                          PostgreSQL holding the identity tables

No outbound call is made: public keys are read from a local file that the
operator refreshes. Problems are reported as fixed codes and setting names; no
value, token, path, connection string or driver message is logged or returned.
"""
from __future__ import annotations

import json
import logging
import os
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from fastapi import FastAPI

from backend.deployment.environment_contract import INSECURE_PASSWORDS

from backend.identity.errors import IdentityError, IdentityProviderUnavailable
from backend.identity.http import get_token_verifier, get_workspace_repository, install_identity_error_handlers
from backend.identity.principal import ClerkSessionTokenVerifier
from backend.identity.repository import PostgresWorkspaceRepository
from services.market_research.evidence_store import MarketEvidenceStore, get_market_evidence_store

ISSUER_VAR = "MARKETOS_IDENTITY_ISSUER"
PARTIES_VAR = "MARKETOS_IDENTITY_AUTHORIZED_PARTIES"
JWKS_VAR = "MARKETOS_IDENTITY_JWKS_FILE"
DATABASE_VAR = "DATABASE_URL"

MAX_JWKS_BYTES = 64 * 1024
MAX_KEYS = 16
MIN_RSA_BITS = 2048
ALGORITHM = "RS256"
CONNECT_TIMEOUT_SECONDS = 5
STATEMENT_TIMEOUT_MS = 5000

_LOOPBACK = frozenset({"localhost", "127.0.0.1", "::1"})
_PRIVATE_JWK_MEMBERS = frozenset({"d", "p", "q", "dp", "dq", "qi", "oth", "k"})
_log = logging.getLogger("marketos.identity")


def load_public_keys(path: Path) -> dict[str, Any]:
    """Parse a public RSA JWKS into ``{kid: key}``. Raises ``ValueError`` with a fixed code."""
    from jwt import PyJWK

    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_JWKS_BYTES + 1)
    except OSError:
        raise ValueError("jwks_unreadable") from None
    if len(raw) > MAX_JWKS_BYTES:
        raise ValueError("jwks_oversize")
    try:
        entries = json.loads(raw)["keys"]
    except (ValueError, KeyError, TypeError, RecursionError):
        raise ValueError("jwks_malformed") from None
    if not isinstance(entries, list) or not 0 < len(entries) <= MAX_KEYS:
        raise ValueError("jwks_malformed")
    keys: dict[str, Any] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("jwks_malformed")
        if _PRIVATE_JWK_MEMBERS & entry.keys():
            raise ValueError("jwks_contains_private_key")
        if entry.get("kty") != "RSA" or entry.get("use", "sig") != "sig" or entry.get("alg", ALGORITHM) != ALGORITHM:
            continue
        kid = entry.get("kid")
        if not isinstance(kid, str) or not kid or kid in keys:
            raise ValueError("jwks_key_id_invalid")
        try:
            key = PyJWK(entry, algorithm=ALGORITHM).key
        except Exception:
            raise ValueError("jwks_malformed") from None
        if key.key_size < MIN_RSA_BITS:
            raise ValueError("jwks_key_too_small")
        keys[kid] = key
    if not keys:
        raise ValueError("jwks_no_usable_key")
    return keys


class JwksFileSignatureVerifier:
    """RS256 check against a local public JWKS, re-read whenever the file changes.

    Replacing the file rotates keys without a restart. If it becomes missing or
    invalid, every token is refused with 503; the last good keys are not kept,
    because removing a key is how an operator revokes it.
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._stamp: tuple[int, int, int] | None = None
        self._keys: dict[str, Any] = {}

    def _current_keys(self) -> dict[str, Any]:
        with self._lock:
            try:
                stat = self._path.stat()
                stamp = (stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size, stat.st_ino)
                if stamp != self._stamp:
                    self._keys = load_public_keys(self._path)
                    self._stamp = stamp
            except (OSError, ValueError) as exc:
                self._keys, self._stamp = {}, None
                _log.warning("signing keys unavailable: %s", type(exc).__name__)
                raise IdentityProviderUnavailable() from None
            return self._keys

    def __call__(self, token: str) -> Mapping[str, Any]:
        import jwt

        keys = self._current_keys()
        try:
            header = jwt.get_unverified_header(token)
            key = keys.get(header.get("kid"))
            if key is None or "crit" in header:
                raise IdentityError()
            # Issuer, expiry, not-before and authorized party are enforced by ClerkSessionTokenVerifier.
            return jwt.decode(
                token,
                key,
                algorithms=[ALGORITHM],
                options={
                    "verify_signature": True,
                    "verify_exp": False,
                    "verify_nbf": False,
                    "verify_iat": False,
                    "verify_aud": False,
                    "verify_iss": False,
                    "verify_sub": False,
                    "verify_jti": False,
                },
            )
        except (jwt.PyJWTError, TypeError, ValueError):
            raise IdentityError() from None


def postgres_connector(dsn: str) -> Callable[[], Any]:
    """Zero-argument psycopg connection factory with bounded connect and statement time."""
    import psycopg

    def connect() -> Any:
        return psycopg.connect(
            dsn,
            connect_timeout=CONNECT_TIMEOUT_SECONDS,
            application_name="marketos-api",
            options=f"-c statement_timeout={STATEMENT_TIMEOUT_MS} -c lock_timeout={STATEMENT_TIMEOUT_MS}",
        )

    return connect


def database_problems(dsn: str) -> tuple[str, ...]:
    """Static checks only; nothing is connected to."""
    try:
        import psycopg
        from psycopg.conninfo import conninfo_to_dict
    except ImportError:
        return ("database_driver_missing",)
    if not dsn:
        return (f"missing:{DATABASE_VAR}",)
    try:
        info = conninfo_to_dict(dsn)
    except psycopg.Error:
        return ("database_url_malformed",)
    problems = []
    hosts = [host for host in str(info.get("host") or "").split(",") if host]
    if not hosts or not info.get("dbname"):
        problems.append("database_url_incomplete")
    # libpq's default silently falls back to plaintext, so a remote host must state its choice.
    if any(host not in _LOOPBACK and not host.startswith("/") for host in hosts) and not info.get("sslmode"):
        problems.append("database_sslmode_not_explicit")
    if str(info.get("password") or "").lower() in INSECURE_PASSWORDS:
        problems.append("database_password_insecure")
    return tuple(problems)


def _is_origin(value: str, *, allow_path: bool = False) -> bool:
    try:
        parts = urlsplit(value)
        host = parts.hostname
        parts.port  # noqa: B018 - raises ValueError on a bad port
    except ValueError:
        return False
    secure = parts.scheme == "https" or (parts.scheme == "http" and host in _LOOPBACK)
    bare = not (parts.username or parts.password or parts.query or parts.fragment)
    return bool(secure and host and bare and "*" not in value and (allow_path or not parts.path))


@dataclass(frozen=True)
class IdentityDeployment:
    """Result of validation. ``repr`` never shows the connection string."""

    status: str  # "unconfigured" | "invalid" | "ready"
    problems: tuple[str, ...] = ()
    issuer: str = ""
    authorized_parties: tuple[str, ...] = ()
    jwks_file: Path | None = field(default=None, repr=False)
    database_url: str = field(default="", repr=False)

    def public_dict(self) -> dict[str, Any]:
        return {"status": self.status, "problems": list(self.problems)}


def read_identity_deployment(environ: Mapping[str, str] | None = None) -> IdentityDeployment:
    env = os.environ if environ is None else environ
    issuer, parties_raw, jwks_raw, dsn = (
        str(env.get(name, "")).strip() for name in (ISSUER_VAR, PARTIES_VAR, JWKS_VAR, DATABASE_VAR)
    )
    # DATABASE_URL alone is not an attempt to configure identity; other services use it.
    if not (issuer or parties_raw or jwks_raw):
        return IdentityDeployment("unconfigured")

    problems = [f"missing:{name}" for name, value in ((ISSUER_VAR, issuer), (PARTIES_VAR, parties_raw), (JWKS_VAR, jwks_raw)) if not value]
    if issuer and not _is_origin(issuer, allow_path=True):
        problems.append("issuer_invalid")
    parties = tuple(dict.fromkeys(part.strip() for part in parties_raw.split(",") if part.strip()))
    if parties_raw and (not parties or not all(_is_origin(party) for party in parties)):
        problems.append("authorized_parties_invalid")
    jwks_file = Path(jwks_raw) if jwks_raw else None
    if jwks_file is not None:
        if not jwks_file.is_absolute():
            problems.append("jwks_path_not_absolute")
        else:
            try:
                load_public_keys(jwks_file)
            except ImportError:
                problems.append("signature_library_missing")
            except ValueError as exc:
                problems.append(str(exc))
    problems.extend(database_problems(dsn))
    if problems:
        return IdentityDeployment("invalid", tuple(problems))
    return IdentityDeployment("ready", (), issuer, parties, jwks_file, dsn)


def configure_identity(app: FastAPI, environ: Mapping[str, str] | None = None) -> IdentityDeployment:
    """Install every provider, or none. Connects to nothing, so a down database is a 503 per request."""
    install_identity_error_handlers(app)
    deployment = read_identity_deployment(environ)
    if deployment.status != "ready":
        if deployment.status == "invalid":
            _log.error("identity configuration rejected, protected routes stay 503: %s", ", ".join(deployment.problems))
        return deployment
    assert deployment.jwks_file is not None
    verifier = ClerkSessionTokenVerifier(
        JwksFileSignatureVerifier(deployment.jwks_file),
        issuer=deployment.issuer,
        authorized_parties=deployment.authorized_parties,
    )
    connect = postgres_connector(deployment.database_url)
    repository = PostgresWorkspaceRepository(connect)
    evidence = MarketEvidenceStore(connect)
    app.dependency_overrides[get_token_verifier] = lambda: verifier
    app.dependency_overrides[get_workspace_repository] = lambda: repository
    app.dependency_overrides[get_market_evidence_store] = lambda: evidence
    _log.info("identity providers configured")
    return deployment
