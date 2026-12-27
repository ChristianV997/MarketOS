"""Deployment wiring: configuration validation, signature checks and the 503 default.

Keys are generated per run. No request leaves the process and no real issuer is involved.
"""
from __future__ import annotations

import json
import os
import time

import pytest

jwt = pytest.importorskip("jwt")
rsa = pytest.importorskip("cryptography.hazmat.primitives.asymmetric.rsa")
pytest.importorskip("psycopg")

from fastapi import Depends, FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend.deployment import identity_wiring as wiring  # noqa: E402
from backend.identity.errors import IdentityError, IdentityProviderUnavailable, StorageUnavailable  # noqa: E402
from backend.identity.http import get_token_verifier, get_workspace_repository, require_principal  # noqa: E402
from services.market_research.evidence_store import get_market_evidence_store  # noqa: E402

ISSUER = "https://issuer.example.test"
PARTY = "https://app.example.test"
LOCAL_DSN = "host=/nonexistent user=u dbname=d"


@pytest.fixture(scope="module")
def keys():
    return {kid: rsa.generate_private_key(public_exponent=65537, key_size=2048) for kid in ("k1", "k2")}


def jwk(key, kid, **extra):
    entry = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
    return {**entry, "kid": kid, "use": "sig", "alg": "RS256", **extra}


def write(path, *entries):
    temporary = path.with_suffix(".new")
    temporary.write_text(json.dumps({"keys": list(entries)}))
    os.replace(temporary, path)


@pytest.fixture
def jwks(tmp_path, keys):
    path = tmp_path / "jwks.json"
    write(path, jwk(keys["k1"], "k1"))
    return path


def environment(jwks, **changes):
    values = {wiring.ISSUER_VAR: ISSUER, wiring.PARTIES_VAR: PARTY, wiring.JWKS_VAR: str(jwks), wiring.DATABASE_VAR: LOCAL_DSN}
    return {**values, **changes}


def sign(key, *, kid="k1", algorithm="RS256", headers=None, **claims):
    now = int(time.time())
    body = {"iss": ISSUER, "sub": "user_1", "azp": PARTY, "iat": now, "nbf": now, "exp": now + 60, **claims}
    return jwt.encode(body, key, algorithm=algorithm, headers={"kid": kid, **(headers or {})})


def application(env):
    app = FastAPI()

    @app.get("/who")
    def who(principal=Depends(require_principal)):
        return {"subject": principal.subject}

    @app.get("/store")
    def store(repository=Depends(get_workspace_repository)):
        raise StorageUnavailable()

    return app, wiring.configure_identity(app, env)


def ask(app, token):
    return TestClient(app).get("/who", headers={"Authorization": f"Bearer {token}"})


@pytest.mark.parametrize("env", [{}, {wiring.DATABASE_VAR: "postgresql://u:p@db/x"}])
def test_unconfigured_stays_503_and_is_silent(env, caplog, keys):
    app, result = application(env)
    assert result.status == "unconfigured" and not app.dependency_overrides
    assert ask(app, sign(keys["k1"])).status_code == 503
    assert not caplog.records


@pytest.mark.parametrize("changes,problem", [
    ({wiring.ISSUER_VAR: ""}, f"missing:{wiring.ISSUER_VAR}"),
    ({wiring.PARTIES_VAR: ""}, f"missing:{wiring.PARTIES_VAR}"),
    ({wiring.JWKS_VAR: ""}, f"missing:{wiring.JWKS_VAR}"),
    ({wiring.DATABASE_VAR: ""}, f"missing:{wiring.DATABASE_VAR}"),
    ({wiring.ISSUER_VAR: "http://issuer.example.test"}, "issuer_invalid"),
    ({wiring.PARTIES_VAR: "*"}, "authorized_parties_invalid"),
    ({wiring.PARTIES_VAR: "https://*.example.test"}, "authorized_parties_invalid"),
    ({wiring.PARTIES_VAR: f"{PARTY},http://app.example.test"}, "authorized_parties_invalid"),
    ({wiring.PARTIES_VAR: f"{PARTY}/"}, "authorized_parties_invalid"),
    ({wiring.PARTIES_VAR: ","}, "authorized_parties_invalid"),
    ({wiring.JWKS_VAR: "jwks.json"}, "jwks_path_not_absolute"),
    ({wiring.JWKS_VAR: "/nonexistent/jwks.json"}, "jwks_unreadable"),
    ({wiring.DATABASE_VAR: "postgresql://u:long-enough@db.example.test/x"}, "database_sslmode_not_explicit"),
    ({wiring.DATABASE_VAR: "postgresql://u:postgres@localhost/x"}, "database_password_insecure"),
    ({wiring.DATABASE_VAR: "postgresql://u@localhost"}, "database_url_incomplete"),
    ({wiring.DATABASE_VAR: "not a dsn"}, "database_url_malformed"),
])
def test_any_invalid_setting_installs_neither_provider(jwks, keys, caplog, changes, problem):
    app, result = application(environment(jwks, **changes))
    assert result.status == "invalid" and problem in result.problems
    assert not app.dependency_overrides
    assert ask(app, sign(keys["k1"])).status_code == 503
    assert problem in caplog.text
    for value in ("long-enough", "db.example.test", str(jwks)):
        assert value not in caplog.text and value not in repr(result)


def test_explicit_tls_on_a_remote_host_is_accepted(jwks):
    env = environment(jwks, **{wiring.DATABASE_VAR: "postgresql://u:long-enough@db.example.test/x?sslmode=verify-full"})
    result = wiring.read_identity_deployment(env)
    assert result.status == "ready" and "long-enough" not in repr(result)


def test_valid_configuration_verifies_a_real_signature(jwks, keys):
    app, result = application(environment(jwks))
    assert result.status == "ready"
    assert {get_token_verifier, get_workspace_repository, get_market_evidence_store} == set(app.dependency_overrides)
    response = ask(app, sign(keys["k1"]))
    assert response.status_code == 200 and response.json() == {"subject": "user_1"}


def test_store_errors_raised_in_handlers_become_503(jwks):
    app, _ = application(environment(jwks))
    response = TestClient(app).get("/store")
    assert response.status_code == 503 and response.json() == {"detail": {"code": "storage_unavailable"}}


@pytest.mark.parametrize("claims,code", [
    ({"exp": 1}, "token_expired"), ({"exp": None}, "invalid_credentials"), ({"iss": "https://other.test"}, "invalid_credentials"),
    ({"azp": "https://other.test"}, "invalid_credentials"), ({"azp": None}, "invalid_credentials"),
    ({"nbf": 9999999999}, "invalid_credentials"), ({"sub": ""}, "invalid_credentials"),
])
def test_validly_signed_token_with_bad_claims_is_401(jwks, keys, claims, code):
    app, _ = application(environment(jwks))
    response = ask(app, sign(keys["k1"], **claims))
    assert response.status_code == 401 and response.json()["detail"]["code"] == code


def test_forged_signatures_are_401(jwks, keys):
    app, _ = application(environment(jwks))
    public_pem = keys["k1"].public_key().public_bytes(
        __import__("cryptography.hazmat.primitives.serialization", fromlist=["x"]).Encoding.PEM,
        __import__("cryptography.hazmat.primitives.serialization", fromlist=["x"]).PublicFormat.SubjectPublicKeyInfo,
    )
    good = sign(keys["k1"])
    head, body, signature = good.split(".")
    import base64
    import hashlib
    import hmac

    def segment(value):
        return base64.urlsafe_b64encode(json.dumps(value).encode()).rstrip(b"=").decode()

    # Algorithm confusion: an HMAC keyed with the public key must not verify.
    hs_input = f"{segment({'alg': 'HS256', 'kid': 'k1', 'typ': 'JWT'})}.{body}"
    hs_signature = base64.urlsafe_b64encode(hmac.new(public_pem, hs_input.encode(), hashlib.sha256).digest()).rstrip(b"=").decode()
    attempts = [
        sign(keys["k2"]),  # another key under a known id
        sign(keys["k2"], kid="k2"),  # an unknown id
        f"{segment({'alg': 'none', 'kid': 'k1'})}.{body}.",
        f"{hs_input}.{hs_signature}",
        f"{head}.{segment({'iss': ISSUER, 'sub': 'admin', 'azp': PARTY, 'exp': 9999999999})}.{signature}",
        sign(keys["k1"], headers={"crit": ["x"], "x": 1}),
        sign(keys["k1"], algorithm="RS512"),
        "not-a-token",
    ]
    for token in attempts:
        assert ask(app, token).status_code == 401


def test_replacing_the_key_file_rotates_and_revokes_without_restart(jwks, keys):
    app, _ = application(environment(jwks))
    old, new = sign(keys["k1"]), sign(keys["k2"], kid="k2")
    assert (ask(app, old).status_code, ask(app, new).status_code) == (200, 401)
    write(jwks, jwk(keys["k1"], "k1"), jwk(keys["k2"], "k2"))
    assert (ask(app, old).status_code, ask(app, new).status_code) == (200, 200)
    write(jwks, jwk(keys["k2"], "k2"))
    assert (ask(app, old).status_code, ask(app, new).status_code) == (401, 200)


def test_broken_or_missing_key_file_is_503_then_recovers(jwks, keys):
    app, _ = application(environment(jwks))
    token, good = sign(keys["k1"]), jwks.read_text()
    assert ask(app, token).status_code == 200
    jwks.write_text("{")
    assert ask(app, token).status_code == 503
    jwks.unlink()
    assert ask(app, token).status_code == 503
    jwks.write_text(good)
    assert ask(app, token).status_code == 200


@pytest.mark.parametrize("mutate,problem", [
    (lambda e: [{**e, "d": "x"}], "jwks_contains_private_key"),
    (lambda e: [e, e], "jwks_key_id_invalid"),
    (lambda e: [{**e, "kid": ""}], "jwks_key_id_invalid"),
    (lambda e: [{**e, "use": "enc"}], "jwks_no_usable_key"),
    (lambda e: [{**e, "alg": "RS1"}], "jwks_no_usable_key"),
    (lambda e: [{"kty": "oct", "k": "c2VjcmV0", "kid": "k1"}], "jwks_contains_private_key"),
    (lambda e: [{**e, "n": "!"}], "jwks_malformed"),
    (lambda e: [], "jwks_malformed"),
    (lambda e: [e] * 17, "jwks_malformed"),
    (lambda e: ["x"], "jwks_malformed"),
])
def test_unsafe_key_sets_are_refused(jwks, keys, mutate, problem):
    write(jwks, *mutate(jwk(keys["k1"], "k1")))
    with pytest.raises(ValueError, match=problem):
        wiring.load_public_keys(jwks)


def test_small_keys_and_oversized_files_are_refused(jwks):
    write(jwks, jwk(rsa.generate_private_key(public_exponent=65537, key_size=1024), "k1"))
    with pytest.raises(ValueError, match="jwks_key_too_small"):
        wiring.load_public_keys(jwks)
    jwks.write_bytes(b" " * (wiring.MAX_JWKS_BYTES + 1))
    with pytest.raises(ValueError, match="jwks_oversize"):
        wiring.load_public_keys(jwks)


def test_verifier_raises_only_identity_errors(jwks, keys):
    check = wiring.JwksFileSignatureVerifier(jwks)
    with pytest.raises(IdentityError):
        check("a.b.c")
    jwks.unlink()
    with pytest.raises(IdentityProviderUnavailable):
        check(sign(keys["k1"]))


def test_production_app_is_unconfigured_in_the_test_environment():
    from backend.api import app

    for name in (wiring.ISSUER_VAR, wiring.PARTIES_VAR, wiring.JWKS_VAR):
        assert not os.environ.get(name)
    assert get_token_verifier not in app.dependency_overrides


def test_removed_key_is_noticed_when_size_and_modified_time_are_preserved(jwks, keys):
    app, _ = application(environment(jwks))
    assert ask(app, sign(keys["k1"])).status_code == 200
    before = jwks.stat()
    jwks.write_text(jwks.read_text().replace('"k1"', '"kX"'))
    os.utime(jwks, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert jwks.stat().st_size == before.st_size
    assert ask(app, sign(keys["k1"])).status_code == 401
