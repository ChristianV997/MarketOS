"""Every route module loads, and one that cannot is named instead of hiding others."""
import subprocess
import sys
from pathlib import Path

import backend.api as api

ROOT = Path(__file__).resolve().parents[1]


def test_every_route_module_loads_with_the_test_requirements():
    assert api.UNAVAILABLE_ROUTES == []


def test_a_broken_route_module_takes_no_other_routes_with_it():
    script = """
import builtins
original_import = builtins.__import__
def broken(name, *args, **kwargs):
    if name == 'api.routes.commerce_mvp':
        raise ValueError('synthetic bad setting')
    return original_import(name, *args, **kwargs)
builtins.__import__ = broken
import backend.api as api
paths = api.app.openapi()['paths']
assert api.UNAVAILABLE_ROUTES == ['api.routes.commerce_mvp'], api.UNAVAILABLE_ROUTES
assert '/api/evaluations' in paths
assert '/api/deployment/readiness' in paths
api._bg_running = api._runtime_services_ready = True
from api.routes.health import ready
assert ready()['unavailable_routes'] == ['api.routes.commerce_mvp']
"""
    result = subprocess.run([sys.executable, "-c", script], cwd=ROOT, capture_output=True, text=True, timeout=90)
    assert result.returncode == 0, result.stderr[-2000:]
