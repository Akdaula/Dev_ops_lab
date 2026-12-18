# Laboratory Work No. 2 — Multi-Tier Application Deployment and CI/CD Automation

| | |
|---|---|
| **Course** | DevOps Introduction, Narxoz University |
| **Student** | Akdaula (GitHub: `Akdaula`) |
| **Repository** | https://github.com/Akdaula/Dev_ops_lab |
| **Final code commit on main** | `4fe316a5c1633d07d4922617d65355a900cbae92` |
| **Date** | 18 December 2026 |

---

## 1. Goal

The goal was to deploy a small task management REST API (Python/Flask) backed by PostgreSQL behind an Nginx reverse proxy using Docker Compose. I verified persistence and failure recovery, automated integration tests and versioned image delivery with GitHub Actions, and extended the service into a small project tracking system (final independent assignment).

## 2. Environment

| Component | Version |
|---|---|
| Host OS | macOS 26.6 (Apple Silicon, arm64) |
| Docker Engine (Docker Desktop) | 29.8.0 |
| Docker Compose | 5.5.1 |
| Git | 2.50.1 |
| GitHub CLI | 2.108.0 |
| CI runner | GitHub Actions `ubuntu-latest` |
| Base images | `python:3.12-slim`, `postgres:16-alpine`, `nginx:alpine` |

Git identity was configured locally for the repository, and all seven commits are authored by `Akdaula`. GitHub access used browser-based device authentication through the GitHub CLI. No token was typed into commands or stored in source files.

## 3. Architecture

```
Browser / curl ──► 127.0.0.1:8080 ──► proxy (nginx:alpine, port 80)
                                          │  proxy_pass http://api:8000
                                          ▼
                                     api (Flask + gunicorn, :8000, non-root user)
                                          │  psycopg, host "db"
                                          ▼
                                     db (postgres:16-alpine, :5432)
                                          │
                                          ▼
                                     named volume "dbdata"
```

* Only `proxy` publishes a host port, and it binds to `127.0.0.1` only. `api` and `db` are reachable only through the Compose network by service name (service discovery through Docker's internal DNS).
* Start-up order uses health-based `depends_on`: `db` must pass `pg_isready` before `api` starts, and `api` must pass its `/health` check before `proxy` starts.
* Configuration (database name, user, password) is kept in `.env`, which is ignored by Git. Only `.env.example`, with a non-secret demo password, is committed. I created a local `.env` with a randomly generated password. `git check-ignore .env` confirmed that the file is ignored.
* GitHub Actions builds and tests the same Compose stack on an Ubuntu runner.

### Repository layout

```
app.py                     Flask API (tasks, status, migrations, metrics)
requirements.txt           Flask 3.1.0, psycopg[binary] 3.2.3, gunicorn 23.0.0
Dockerfile                 python:3.12-slim, non-root "appuser", gunicorn on :8000
compose.yaml               db / api / proxy services, health checks, named volume
nginx.conf                 reverse proxy to http://api:8000
smoke.sh                   automated integration tests
.env.example               demo configuration (no real secrets)
.gitignore, .dockerignore  keep .env, caches and .git out of Git / build context
.github/workflows/ci.yml   Integration CI and versioned image artifact
evidence/                  raw logs of local verification
report/                    this report and screenshots
```

## 4. Guided implementation

### 4.1 Build and start

```bash
cp .env.example .env              # then replaced the password with a random one
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 120
docker compose ps
```

Service list (only the proxy publishes a host port):

```
SERVICE   IMAGE                STATUS                    PORTS
api       task-api:v3          Up 20 minutes (healthy)   8000/tcp
db        postgres:16-alpine   Up 20 minutes (healthy)   5432/tcp
proxy     nginx:alpine         Up 20 minutes             127.0.0.1:8080->80/tcp
```

### 4.2 Functional verification (2026-12-18 14:25:45 UTC)

```
GET  /health                          -> HTTP/1.1 200 OK
POST /tasks {"title":"Deploy version one"} -> HTTP/1.1 201 CREATED  {"id":1,"title":"Deploy version one"}
GET  /tasks                           -> HTTP/1.1 200 OK       [{"id":1,"title":"Deploy version one"}]
POST /tasks {"title":""}              -> HTTP/1.1 400 BAD REQUEST {"error":"Invalid title"}
```

The generated task ID was **1**. `bash smoke.sh` printed `All smoke tests passed`.

**Why `set -euo pipefail`?** `-e` stops the script at the first failing command, so a failed `test` or `curl -f` fails the CI step. `-u` treats undefined variables as errors, which catches typos such as `$stauts`. `-o pipefail` makes a pipeline fail if any command in it fails. Without it, `curl ... | grep -q ok` would report only `grep`'s result and hide a failed `curl`. Together they make sure the test cannot silently pass.

### 4.3 Persistence and recovery

| Step (UTC) | Command | Result |
|---|---|---|
| 14:25:46 | `docker compose down` then `up -d --wait` | `GET /tasks` still returned task 1 "Deploy version one" |
| 14:25:59 | `docker compose stop db` | `GET /health` → **503** `{"status":"unavailable"}` |
| 14:25:59 | `docker compose start db` and `up -d --wait` | `GET /health` → **200** `{"status":"ok"}` |

The named volume `dbdata` outlives the containers. The API returns 503 instead of crashing while the database is down and recovers automatically because every request opens a new short-lived connection. Full log: `evidence/local-verification.txt`.

## 5. CI and versioned delivery

The workflow `.github/workflows/ci.yml` (job `integration`, `ubuntu-latest`, 15-minute timeout, `contents: read` permissions) runs on every push and pull request:

1. Check out the code, copy `.env.example` to `.env`, run `docker compose up -d --build --wait`.
2. Run `bash smoke.sh`.
3. On pushes to `main` only: `docker save task-api:$GITHUB_SHA | gzip` and upload it as artifact `task-api-<commit SHA>` (kept for 3 days).
4. Always print the Compose logs and run `docker compose down -v` for diagnostics and cleanup.

The workflow was added on branch `feature/ci` through pull request [#1](https://github.com/Akdaula/Dev_ops_lab/pull/1) and merged only after CI passed.

### Workflow runs

| Purpose | Branch / event | Result | Run |
|---|---|---|---|
| CI on PR #1 | `feature/ci` (push) | ✅ success | https://github.com/Akdaula/Dev_ops_lab/actions/runs/50317377105 |
| CI on PR #1 | `feature/ci` (pull_request) | ✅ success | https://github.com/Akdaula/Dev_ops_lab/actions/runs/50317378133 |
| Main after merge, artifact `task-api-588c867…` | `main` (push) | ✅ success | https://github.com/Akdaula/Dev_ops_lab/actions/runs/50317579496 |
| Controlled failure (expect 422) | `feature/ci-failure-demo` | ❌ failure | https://github.com/Akdaula/Dev_ops_lab/actions/runs/50317874108 |
| Fix (expect 400 again) | `feature/ci-failure-demo` | ✅ success | https://github.com/Akdaula/Dev_ops_lab/actions/runs/50318130149 |
| Final PR #2, tests only | `feature/project-tracking` (pull_request) | ❌ failure | https://github.com/Akdaula/Dev_ops_lab/actions/runs/50318557230 |
| Final PR #2, tests and implementation | `feature/project-tracking` (pull_request) | ✅ success | https://github.com/Akdaula/Dev_ops_lab/actions/runs/50318828649 |
| Final main, artifact `task-api-4fe316a…` (53.4 MB) | `main` (push) | ✅ success | https://github.com/Akdaula/Dev_ops_lab/actions/runs/50319173316 |

## 6. Failure diagnosis and rollback

### 6.1 Controlled CI failure

On branch `feature/ci-failure-demo` I changed the expected invalid-input status in `smoke.sh` from 400 to 422 (commit `844dc1b`). The **Integration tests** step failed:

```
Run bash smoke.sh
##[error]Process completed with exit code 1.
```

The API correctly returned 400, so `test "$status" = 422` returned a non-zero exit code. Because of `set -e`, the script stopped and the step failed. The build and start steps stayed green, which shows the stack itself was healthy and only the test expectation was wrong. Restoring 400 (commit `700817e`) made the run green again. This branch was intentionally **not** merged.

### 6.2 Local version rollback (2026-12-18 14:43 UTC)

```bash
IMAGE_TAG=v1 docker compose build api && IMAGE_TAG=v1 docker compose up -d --no-build --wait
git switch -c feature/version-two      # /health now also returns "version":"v2"
IMAGE_TAG=v2 docker compose build api && IMAGE_TAG=v2 docker compose up -d --no-build --wait
IMAGE_TAG=v1 docker compose up -d --no-build --wait   # rollback without rebuilding
docker compose images
```

| Deployment | `GET /health` |
|---|---|
| v1 | `{"status":"ok"}` |
| v2 | `{"status":"ok","version":"v2"}` |
| rollback to v1 | `{"status":"ok"}` |

After the rollback `GET /tasks` still returned both existing tasks, and `docker compose images` showed `task-api:v1` running. Nginx did not return 502, so no proxy restart was needed. The image rollback did not touch the database, because rollback of an image does not roll back schema changes. Full log: `evidence/rollback.txt`.

## 7. Final independent assignment — project tracking

Work was done on branch `feature/project-tracking` and merged through pull request [#2](https://github.com/Akdaula/Dev_ops_lab/pull/2).

### 7.1 Design

* **Status field and migration.** I added a small versioned migration runner. A `schema_migrations` table records applied versions, and a PostgreSQL advisory lock serializes concurrent migrators. The migrations are append-only:
    1. `CREATE TABLE IF NOT EXISTS tasks (id SERIAL PRIMARY KEY, title TEXT NOT NULL)`
    2. `ALTER TABLE tasks ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'pending'`
    3. `ALTER TABLE tasks ADD CONSTRAINT tasks_status_check CHECK (status IN ('pending','done'))`
    4. `CREATE INDEX IF NOT EXISTS tasks_status_idx ON tasks (status)`

    Migrations run during the readiness check, like in the guided example, inside one transaction, so a failed migration leaves the schema unchanged.

* **`PATCH /tasks/<id>`** with body `{"status": "pending" | "done"}` returns **200** with the updated task, **400** for an invalid or missing status or a non-JSON body, and **404** when the ID does not exist.

* **`GET /tasks?status=<value>`** filters with a parameterized query (`WHERE status = %s`). An unknown status value returns **400**.

* **`GET /metrics`** (optional challenge) is read-only and returns `{"tasks_total": N, "tasks_by_status": {"pending": n, "done": m}}`.

* All SQL uses bound parameters, and no user input is concatenated into SQL.

### 7.2 Extended smoke test

`smoke.sh` now checks the following, and each failure prints the expected and actual status codes and the response body:

| Case | Expected |
|---|---|
| Health | 200, `"ok"` |
| Create valid task (default status `pending`) | 201 |
| Create invalid task (empty title) | 400 |
| Created task is listed | present |
| PATCH status to `done` | 200, `"status":"done"` |
| PATCH invalid status `archived` | 400 |
| PATCH non-JSON body | 400 |
| PATCH missing ID `999999999` | 404 |
| Filter `?status=done` contains the task | 200, present |
| Filter `?status=pending` excludes it | 200, absent |
| Filter `?status=unknown` | 400 |
| Metrics contain `pending` and `done` | 200 |

### 7.3 Local results (2026-12-18 14:44–14:45 UTC)

**Migration preserved existing records.** The stack ran on the v1 image with two existing tasks, and the v3 image was then deployed on the same volume:

```
before: [{"id":1,"title":"Deploy version one"},{"id":2,"title":"ci-task-1797603946"}]
after:  [{"id":1,"status":"pending","title":"Deploy version one"},
         {"id":2,"status":"pending","title":"ci-task-1797603946"}]

 version |          applied_at
---------+-------------------------------
       1 | 2026-12-18 14:44:57.482827+00
       2 | 2026-12-18 14:44:57.482827+00
       3 | 2026-12-18 14:44:57.482827+00
       4 | 2026-12-18 14:44:57.482827+00
```

* `bash smoke.sh` printed `All smoke tests passed`, and `/metrics` returned `{"tasks_by_status":{"done":1,"pending":2},"tasks_total":3}`.
* **Container replacement (14:44:58):** after `down` and `up`, all three tasks were still listed with their statuses.
* **Database outage (14:45:11):** `stop db` made `/health` return **503**. After `start db`, `/health` returned **200**.
* **Rollback after migration:** deploying the old `task-api:v1` image on the migrated database returned **200** for `GET /tasks`. Deploying v3 again worked as before.

Full log: `evidence/final-assignment.txt`.

### 7.4 Failing run, then passing run

The PR was built in a test-first way. The first commit (`2ce5a22`) added only the new tests, so CI failed because the API did not return a `status` field yet ([run 50318557230](https://github.com/Akdaula/Dev_ops_lab/actions/runs/50318557230)). The second commit (`4fe316a`) added the implementation, and CI passed ([run 50318828649](https://github.com/Akdaula/Dev_ops_lab/actions/runs/50318828649)). The PR was merged only after that. The final `main` workflow succeeded and produced the versioned artifact `task-api-4fe316a5c1633d07d4922617d65355a900cbae92` ([run 50319173316](https://github.com/Akdaula/Dev_ops_lab/actions/runs/50319173316)).

### 7.5 Backward compatibility of the migration

The migration is **additive**. It adds a column with a default value, a check constraint that every existing row already satisfies, and an index. As a result:

* Existing rows get `status = 'pending'` automatically, and no data is lost.
* The **old v1 code still works** on the new schema. It selects only `id, title` and inserts only `title`, so the default fills `status`. This was confirmed by the rollback test above, which makes rolling back the image safe.
* Rolling back the image does **not** roll back the schema. The `status` column and the `schema_migrations` records stay. If v3 is deployed again, the runner sees that versions 1–4 were already applied and does nothing.
* A breaking change, such as renaming or dropping `title`, would need an expand/contract approach: add the new structure, deploy code that supports both, migrate the data, and remove the old structure only in a later release.

## 8. Evidence log

| Check | Expected | Actual / evidence |
|---|---|---|
| Health | 200 | 200 `{"status":"ok"}` (14:25:45 UTC); screenshot 1 |
| Valid POST | 201 | 201, task id **1** "Deploy version one" |
| Invalid POST | 400 | 400 `{"error":"Invalid title"}` |
| Persistence | Task retained | Task 1 present after `down` and `up` (14:25:46); all 3 tasks present after the final container replacement (14:44:58) |
| DB outage / recovery | 503 / 200 | 503 at 14:25:59, then 200 after `start db`; repeated at 14:45:11 |
| CI failure / fix | Red / green | ❌ run 50317874108 → ✅ run 50318130149; final PR ❌ 50318557230 → ✅ 50318828649 |
| Rollback | v1 restored | v2 returned `"version":"v2"`; after rollback v1 returned `{"status":"ok"}` with tasks intact |
| PATCH / filter / missing ID | 200 / 400 / 404 | Verified by `smoke.sh` locally and in CI |
| Versioned artifact | Produced on main | `task-api-4fe316a5c1633d07d4922617d65355a900cbae92` (53.4 MB) |

## 9. Screenshots

These are taken through the proxy at `http://localhost:8080` in Chrome.

**1. `GET /health`**

![health](screenshots/browser-health.png)

**2. `GET /tasks`**, migrated tasks with status

![tasks](screenshots/browser-tasks.png)

**3. `GET /tasks?status=done`**

![filter done](screenshots/browser-tasks_status_done.png)

**4. `GET /metrics`**

![metrics](screenshots/browser-metrics.png)

## 10. Control questions

1. **Image vs container.** An image is a read-only, packaged template: filesystem layers plus metadata. A container is a running or stopped instance of an image with its own writable layer.
2. **Why Compose?** It defines and manages related services, networks and volumes declaratively in one file, so the whole stack starts the same way locally and in CI.
3. **Why a volume?** It keeps data independent of the container lifecycle. The database survived `docker compose down` and container replacement.
4. **Why a reverse proxy?** It provides a single entry point, is the only published port, and routes requests to internal services. TLS, rate limiting or caching could be added there later.
5. **Why health checks?** They show real readiness, not just that a process is running, and Compose uses them to order start-up (`service_healthy`).
6. **CI vs CD?** CI validates every change automatically by building and testing it. Continuous delivery packages the tested result as a release-ready artifact. Here that is the image saved per commit, and it is not deployed to production automatically.
7. **Why commit-based tags?** They link each artifact to the exact source revision it was built and tested from, which makes it traceable and reproducible.
8. **Why keep `.env` out of Git?** To prevent accidental credential exposure. Git history is permanent and easily shared, so only a non-secret `.env.example` is committed.

## 11. Reflection

**Failure encountered.** The first `git push` failed with `fatal: could not read Username for 'https://github.com'`. The evidence was that `git config credential.helper` showed only `osxkeychain` with no stored GitHub credentials, `~/.ssh` did not exist, and `gh auth status` reported no login. The fix was to install the GitHub CLI and authenticate with the browser device flow (`gh auth login`), so no token was typed or stored in files. The next push, which added the workflow file, was rejected with `refusing to allow an OAuth App to create or update workflow .github/workflows/ci.yml without workflow scope`. The error message named the missing permission directly, so I ran `gh auth refresh -s workflow`, and the push succeeded. The lesson is to read the remote error message carefully, because GitHub treats changes to CI configuration as a separate, more privileged permission.

**Controls needed before production.**

* **Authentication and authorization:** the API is currently open to anyone who can reach it. It needs user authentication (for example OIDC or JWT) and per-user or per-project access control.
* **TLS:** terminate HTTPS at the proxy with managed certificates, and redirect HTTP to HTTPS.
* **Secret management:** use a secrets manager (Vault, cloud secret stores or Docker secrets) instead of `.env` files, with regular rotation and a least-privilege database user.
* **Backups:** schedule `pg_dump` or WAL archiving, store copies off-host, and regularly test restores. Migrations should be run by a dedicated tool such as Alembic or Flyway, not during health checks.
* **Dependency and image scanning:** run Dependabot or Renovate, `pip-audit`, and container scanning (for example Trivy) in CI. Pin base image digests and sign images.
* **Monitoring:** `/metrics` is only a business counter. It is not a substitute for a full monitoring system, because it has no history, alerting, latency or error-rate data, resource metrics, logs or traces. Production needs Prometheus and Grafana (or similar), centralized logs, alerting and uptime checks.
* **Operations:** add resource limits, restart policies, multiple API replicas behind the proxy, rate limiting, and a registry with an approval step before deployment.

## 12. Conclusion

The task service was deployed as a three-tier Docker Compose stack in which only Nginx is exposed. The checks show that data persists across container replacement, that the API reports 503 during a database outage and recovers to 200 automatically, and that an image rollback restores the previous version without data loss. GitHub Actions runs the same stack and the integration tests on every push and pull request. The pipeline turned red for a deliberate test error and for unimplemented features, and green after the fixes. Each successful build of `main` produces a commit-tagged image artifact. The final assignment added task status with a backward-compatible migration, status updates, filtering and a metrics endpoint, all verified automatically. No secrets were committed.
