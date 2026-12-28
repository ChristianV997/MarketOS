#!/usr/bin/env bash
# Rebuild the production-shaped API and confirm that its order database and the
# stop file are still there. Uses its own project name and removes it afterwards.
set -euo pipefail

cd "$(dirname "$0")/../.."
# A throwaway value: the compose file refuses to start without one.
export POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-$(head -c 16 /dev/urandom | od -An -tx1 | tr -d ' \n')}"
compose=(docker compose -p marketos-persistence -f docker-compose.prod.yml)
trap '"${compose[@]}" down --volumes --remove-orphans >/dev/null 2>&1 || true' EXIT

"${compose[@]}" up -d --build api
"${compose[@]}" exec -T api python -c '
import sqlite3
connection = sqlite3.connect("data/marketos.db", timeout=30)
connection.execute("create table ci_probe (value text)")
connection.execute("insert into ci_probe values (?)", ("kept",))
connection.commit()'
"${compose[@]}" exec -T api touch state/KILL_SWITCH backend/state/ci_probe

"${compose[@]}" up -d --build --force-recreate api
"${compose[@]}" exec -T api python -c '
import os, sqlite3
row = sqlite3.connect("data/marketos.db", timeout=30).execute("select value from ci_probe").fetchone()
assert row == ("kept",), row
assert os.path.exists("state/KILL_SWITCH"), "the stop file did not survive the rebuild"
assert os.path.exists("backend/state/ci_probe"), "backend/state did not survive the rebuild"
print("orders, stop file and backend state survived the rebuild")'
