# Campus Status runbook

**Owner / environment:** Akdaula; local Docker Desktop only. The service listens on `127.0.0.1:8080`.

**Required tools (versions used):** Git 2.50.1, Python 3.12+ (3.14.3 locally), Docker 29.8.0, Compose 5.5.1, curl 8.5.0, Trivy 0.77.0.

Run everything from `CSS6004_DevOps_Project/`. Use `python3` if `python` is not available.

## Prepare

```bash
git clone --branch v1.0.0 https://github.com/Akdaula/Dev_ops_lab.git
cd Dev_ops_lab/CSS6004_DevOps_Project
unset APP_IMAGE DEMO_FAIL          # shell values override the env files
python3 -m unittest discover -s tests -v
python3 scripts/check_config.py
docker build --build-arg APP_VERSION=1.0.0 -t campus-status:1.0.0 .
docker build --build-arg APP_VERSION=1.1.0 -t campus-status:1.1.0 .
```

Port 8080 must be free. Lab 2 in the same repository also uses it; stop it with `docker compose down` in the repository root.

Before a release, run the critical gate. Any nonzero exit stops the release:

```bash
trivy image --scanners vuln --severity CRITICAL --exit-code 1 campus-status:1.0.0
```

## Normal deployment

```bash
bash scripts/deploy.sh deploy/stable.env       # or deploy/candidate.env
curl -i http://127.0.0.1:8080/healthz
python3 scripts/probe.py --count 20 --output evidence/baseline.json
```

Expected: exit 0, HTTP 200, the intended `version`, and at least 19 of 20 successes.

## Health check and metrics endpoints

| Endpoint | Meaning |
|---|---|
| `/healthz` | 200 healthy, 503 unhealthy; includes the version |
| `/api/status` | Service status; the probe measures this one |
| `/metrics` | Request and error counters; they reset when the container is replaced |

Logs: `docker compose logs --no-color`

## Incident decision and communications

1. Investigate any unhealthy check. Declare an incident when a 20-request probe is below 95%.
2. Record the UTC detection time.
3. Save health output, probe JSON, metrics and logs **before** replacing the container.
4. Post a status update: impact, suspected cause, planned rollback, next update time.
5. Roll back first and analyse the cause afterwards.

Probe status 0 means no HTTP response at all. Check the port and container before calling it a 503.

## Rollback

Known-good release: `campus-status:1.0.0` with `deploy/stable.env`. Do not rebuild it.

```bash
bash scripts/deploy.sh deploy/stable.env
```

## Verification

```bash
docker inspect css6004-app-1 --format '{{.Config.Image}} {{.Image}} {{.State.Health.Status}}'
curl -s http://127.0.0.1:8080/api/status
python3 scripts/probe.py --count 20 --output evidence/recovery.json
```

Recovery is confirmed only when the image ID matches the 1.0.0 row in `release_register.csv`, the container is healthy and a new probe passes.

## Cleanup

```bash
docker compose --env-file deploy/stable.env down --remove-orphans
```

## Backup scope

The service is stateless, so there is no database to back up. Keep the Git repository, image IDs, env files and `evidence/`. Optional image archive (not performed or tested in this project):

```bash
docker image save -o evidence/stable-image.tar campus-status:1.0.0
docker image load -i evidence/stable-image.tar
```

After a restore, compare the image ID with the register and run the verification steps.

## Dashboard and alert design

| Panel | Data | Alert |
|---|---|---|
| Availability | Probe successes / attempts, 95% line | Batch below 95% |
| API error ratio | Errors / requests over 5 minutes | Above 5% for 1 minute |
| Service health | `/healthz` status and version | Any unhealthy result |
| Recovery time | Detection to verified recovery | None; review after each incident |

`ops/alert-example.yml` holds the error-ratio rule. Its syntax was checked with `promtool`; no Prometheus server was deployed, so it is a design, not a running alert.
