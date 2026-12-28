"""The suite writes to its temporary state directory and stays off the network."""
import json
import os
import socket

import pytest

import backend.ci.hyperparam_meta as hp_meta


def test_outside_hosts_are_refused():
    with pytest.raises(socket.gaierror):
        socket.getaddrinfo("example.com", 443)


def test_hyperparameter_history_is_written_outside_the_checkout():
    assert os.path.dirname(hp_meta.META_HP_PATH) == os.environ["MARKETOS_STATE_DIR"]


def test_the_checked_in_history_seeds_a_new_state_directory(tmp_path, monkeypatch):
    seed = tmp_path / "seed.json"
    seed.write_text(json.dumps({"history": [1], "best": {}}))
    monkeypatch.setattr(hp_meta, "SEED_PATH", str(seed))
    monkeypatch.setattr(hp_meta, "META_HP_PATH", str(tmp_path / "state" / "meta.json"))

    meta = hp_meta.load_hp_meta()
    assert meta["history"] == [1]

    hp_meta.save_hp_meta({"history": [1, 2], "best": {}})
    assert hp_meta.load_hp_meta()["history"] == [1, 2]
    assert json.loads(seed.read_text())["history"] == [1]
