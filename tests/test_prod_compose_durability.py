"""The production-shaped compose file keeps its database and restarts its services."""
from pathlib import Path

import yaml


def _compose():
    path = Path(__file__).resolve().parents[1] / "docker-compose.prod.yml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_database_lives_in_a_named_volume():
    compose = _compose()
    assert "pg_data:/var/lib/postgresql/data" in compose["services"]["db"]["volumes"]
    assert "pg_data" in compose["volumes"]


def test_every_service_restarts_unless_stopped():
    services = _compose()["services"]
    assert {name: service.get("restart") for name, service in services.items()} == {
        name: "unless-stopped" for name in services}
