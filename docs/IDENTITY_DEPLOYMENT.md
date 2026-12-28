# Identity deployment

Status: **implemented and tested with generated keys on a throwaway PostgreSQL server. Not deployed. Never run against a real issuer.**

`backend/api.py` calls `configure_identity(app)` once. It installs the token verifier and the workspace repository only if every setting below is valid. Otherwise it installs neither, and protected routes keep answering 503.

| Setting | Meaning |
| --- | --- |
| `MARKETOS_IDENTITY_ISSUER` | Exact `iss` of the session tokens, `https` only (plain `http` is accepted for localhost). |
| `MARKETOS_IDENTITY_AUTHORIZED_PARTIES` | Comma-separated origins accepted in `azp`. No wildcards, paths or trailing slash. |
| `MARKETOS_IDENTITY_JWKS_FILE` | Absolute path of a file with the issuer's **public** JWKS. A file holding a private key is refused. |
| `DATABASE_URL` | PostgreSQL connection. A remote host must state `sslmode`; use `verify-full` where you can. Secret: keep it in the platform's secret store. |

A rejected configuration logs one error with fixed problem codes and setting names, never values.

## First deployment

1. Apply `deploy/supabase/schema.sql` (it creates the `workspaces` catalog).
2. Save the issuer's public JWKS to the file. The API never fetches it.
3. Set the four settings, then run:

```sh
python scripts/identity_admin.py migrate            # lists pending files
python scripts/identity_admin.py migrate --apply
python scripts/identity_admin.py create-workspace --type internal --name "My portfolio" --apply
python scripts/identity_admin.py add-member --workspace ws_... --subject user_... --role internal_operator --apply
python scripts/identity_admin.py check              # exit code 0 when ready
```

4. Restart the API. Settings are read at startup.

The database role must own the tables. Row-level security is on with no policies, so any other role reads zero rows and every request becomes 403.

## Behavior

* **Signature:** RS256 only, RSA keys of at least 2048 bits, chosen by `kid`. Issuer, expiry, not-before, authorized party and subject are then checked by `ClerkSessionTokenVerifier`.
* **Key rotation:** replace the file (write a new file, then rename it). The next request uses it; no restart. Removing a key revokes it. A missing or invalid file gives 503, never the previous keys.
* **Revoking a person:** `remove-member --apply`. Memberships are read on every request, so the next request is refused. A signed-out token stays valid until its `exp`; this service has no session revocation list.
* **Outage:** a database that is down or not migrated gives 503 `storage_unavailable`. Connecting is limited to 5 s and a statement to 5 s.
* **Lifecycle:** each repository call opens and closes its own connection, so there is no pool to drain at shutdown. Use a pooler close to the API if connection setup becomes a cost.
* **Migrations:** each file commits with its ledger row in `marketos_schema_migrations`, under an advisory lock. An interrupted run resumes; a file edited after it was applied is refused. A database where the files were applied by hand is refused too: start from a new one.

## Settings saved before sign-in

Budget ceilings and integrations saved under a workspace *name* are ignored by the API. To move them, stop the API and run `python scripts/identity_admin.py adopt-settings --workspace ws_... --from "old name"`, check the output, then repeat with `--apply`. It refuses to overwrite settings the workspace already has. It also refuses a name that several old entries share (use the entry's id from `state/workspaces.json` as `--from`), and settings labelled for the other workspace type (client or internal). Live mode is never copied; the old entry is kept, so undoing it means deleting the `ws_...` entry from `state/workspaces.json`.

PostgreSQL alone decides which workspace a caller acts for. An entry in `state/workspaces.json` only holds settings, and the key it is stored under is its workspace id. No migration is needed for old entries, and nothing rewrites them when they are read:

* An entry without a `workspace_id` belongs to its key. Its name never becomes a second id.
* An entry whose `workspace_id` names another workspace is refused: service routes answer an error and record nothing. Correct that entry by hand.
* A name that several entries share selects none of them. The command-line tools stop with `ambiguous_workspace_name`; rename one of the entries.
* A service run never changes saved settings. A change made while a run is in progress is kept, and applies to the next run.

Records saved under a name or `default` (service runs, evidence, plans) are kept on disk but not shown. They are not moved automatically, because nothing proves which workspace they belong to.

## Rollback

Unset `MARKETOS_IDENTITY_*` and restart: every protected route returns to 503. To remove the tables, take a backup and run `python scripts/identity_admin.py rollback --apply` once per step, newest first; without `--apply` it only names the next step. Each step deletes its tables and its ledger rows together.

## Dependencies

* `PyJWT[crypto]` (MIT; `cryptography` is Apache-2.0 or BSD-3-Clause). PyJWT was already installed through the Supabase client.
* `psycopg[binary]` (LGPL-3.0-only), used unmodified as a library.
