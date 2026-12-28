"""The production-shaped compose file keeps its data and restarts its services.

scripts/ci/check_prod_persistence.sh proves the same on a real rebuild.
"""
import os
import sqlite3
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


def _compose():
    return yaml.safe_load((ROOT / "docker-compose.prod.yml").read_text(encoding="utf-8"))


def test_database_lives_in_a_named_volume():
    compose = _compose()
    assert "pg_data:/var/lib/postgresql/data" in compose["services"]["db"]["volumes"]
    assert "pg_data" in compose["volumes"]


def test_orders_and_the_stop_file_live_in_named_volumes():
    compose = _compose()
    mounts = dict(entry.split(":") for entry in compose["services"]["api"]["volumes"])
    assert mounts == {"app_state": "/app/state", "app_backend_state": "/app/backend/state",
                      "app_db": "/app/persist"}
    assert set(mounts) <= set(compose["volumes"])


def test_image_creates_each_mounted_directory_and_links_the_order_database():
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    prepare = dockerfile.split("COPY . .", 1)[1].split("USER marketos", 1)[0]
    for directory in ("/app/state", "/app/backend/state", "/app/persist"):
        assert directory in prepare.split("&&", 1)[0]
    assert "ln -s ../persist/marketos.db /app/data/marketos.db" in prepare
    assert "data/marketos.db*" in (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()


def test_sqlite_writes_through_the_link_into_the_volume(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "persist").mkdir()
    link = tmp_path / "data" / "marketos.db"
    try:
        os.symlink("../persist/marketos.db", link)
    except OSError:
        pytest.skip("this platform does not allow symlinks here")
    connection = sqlite3.connect(link)
    connection.execute("create table orders (id text)")
    connection.execute("insert into orders values ('o1')")
    connection.commit()
    connection.close()
    stored = tmp_path / "persist" / "marketos.db"
    assert stored.is_file() and not stored.is_symlink()
    assert sqlite3.connect(stored).execute("select id from orders").fetchone() == ("o1",)


def test_every_service_restarts_unless_stopped():
    services = _compose()["services"]
    assert {name: service.get("restart") for name, service in services.items()} == {
        name: "unless-stopped" for name in services}
