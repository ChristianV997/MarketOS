"""The API writes a product page; the orchestrator, already running, must see it and not erase it."""
from __future__ import annotations

import json
import subprocess
import sys
import threading

import pytest

from backend.commerce.brands import Brand, BrandRegistry
from backend.commerce.catalog import CatalogEntry, ProductCatalog


@pytest.fixture(autouse=True)
def state(monkeypatch, tmp_path):
    monkeypatch.setattr("backend.core.persistence.STATE_DIR", str(tmp_path))
    return tmp_path


def entry(product_id, **fields):
    return CatalogEntry(product_id=product_id, brand_id="b", title=product_id, retail_price=1.0, **fields)


def brand(brand_id):
    return Brand(brand_id=brand_id, name=brand_id, category=brand_id)


def ids(path):
    return {row["product_id"] for row in json.loads(path.read_text())["entries"]}


def test_a_product_added_by_another_process_is_seen_and_kept(state):
    api, orchestrator = ProductCatalog(), ProductCatalog()
    orchestrator.register(entry("old"))
    api.register(entry("new", supplier_product_id="vid_1"))
    assert orchestrator.get("new").supplier_product_id == "vid_1"
    api.register(entry("newer"))
    orchestrator.update("old", retail_price=2.0)
    assert ids(state / "catalog.json") == {"old", "new", "newer"}
    assert api.get("old").retail_price == 2.0 and len(api.all()) == 3 and len(api.for_brand("b")) == 3


def test_two_processes_changing_one_product_keep_both_changes():
    first, second = ProductCatalog(), ProductCatalog()
    first.register(entry("p"))
    second.get("p")
    first.update("p", retail_price=9.0)
    second.update("p", stock_ok=False)
    stored = ProductCatalog().get("p")
    assert (stored.retail_price, stored.stock_ok) == (9.0, False)


def test_brands_are_shared_too():
    api, orchestrator = BrandRegistry(), BrandRegistry()
    orchestrator.ensure_default()
    api.upsert(brand("beauty"))
    assert orchestrator.get("beauty") is not None
    api.upsert(brand("home"))
    assert orchestrator.resolve_for_category("home").brand_id == "home"
    orchestrator.upsert(brand("pets"))
    assert {b.brand_id for b in api.all()} == {"default", "beauty", "home", "pets"}


def test_a_change_that_could_not_be_saved_is_kept_and_saved_later(monkeypatch, state):
    catalog, other = ProductCatalog(), ProductCatalog()
    with monkeypatch.context() as broken:
        broken.setattr("backend.core.persistence.write_text_atomic",
                       lambda *a: (_ for _ in ()).throw(OSError("disk full")))
        catalog.register(entry("mine"))
    other.register(entry("theirs"))
    assert catalog.get("mine") and catalog.get("theirs")
    catalog.register(entry("next"))
    assert ids(state / "catalog.json") == {"mine", "theirs", "next"}


def test_an_unreadable_file_is_kept_and_the_catalog_still_answers(state):
    catalog = ProductCatalog()
    catalog.register(entry("p"))
    assert catalog.get("p")
    (state / "catalog.json").write_text('{"entries": [{"produ')
    catalog.register(entry("q"))
    assert catalog.get("p") and catalog.get("q")
    assert (state / "catalog.json").read_text() == '{"entries": [{"produ'


def test_threads_and_processes_do_not_drop_each_others_products(state):
    script = ("import sys\nfrom backend.commerce.catalog import CatalogEntry, product_catalog\n"
              "for n in range(20):\n product_catalog.register(CatalogEntry(product_id=f'{sys.argv[1]}{n}',"
              " brand_id='b', title='t', retail_price=1.0))\n")
    import os
    env = {**os.environ, "MARKETOS_STATE_DIR": str(state)}
    writers = [subprocess.Popen([sys.executable, "-c", script, name], env=env) for name in ("x", "y")]
    catalog = ProductCatalog()
    threads = [threading.Thread(target=lambda t=t: [catalog.register(entry(f"t{t}_{n}")) for n in range(10)])
               for t in range(3)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert [writer.wait(timeout=60) for writer in writers] == [0, 0]
    assert len(ids(state / "catalog.json")) == 70 and len(catalog.all()) == 70


def test_a_change_that_failed_to_save_does_not_undo_a_newer_one(state, monkeypatch):
    from backend.commerce import shared_registry

    ours, theirs = ProductCatalog(), ProductCatalog()
    ours.register(entry("p"))
    assert theirs.get("p")
    save = shared_registry.update_json
    monkeypatch.setattr(shared_registry, "update_json", lambda *a: (_ for _ in ()).throw(OSError("disk full")))
    ours.update("p", retail_price=12.0)
    ours.register(entry("new"))
    monkeypatch.setattr(shared_registry, "update_json", save)
    theirs.update("p", status="paused")

    ours.register(entry("third"))
    fresh = ProductCatalog()
    assert fresh.get("p").status == "paused" and fresh.get("new") and fresh.get("third")


def test_a_file_that_failed_to_load_is_read_again(state, monkeypatch):
    from backend.commerce import shared_registry

    ProductCatalog().register(entry("p"))
    reader = ProductCatalog()
    load = shared_registry.load_json
    monkeypatch.setattr(shared_registry, "load_json", lambda path: (_ for _ in ()).throw(OSError("busy")))
    assert reader.get("p") is None
    monkeypatch.setattr(shared_registry, "load_json", load)
    assert reader.get("p")
