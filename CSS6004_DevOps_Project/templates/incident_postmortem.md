# Blameless incident review

**Incident ID / date:** CS-2026-12-25-01, 25 December 2026. This was a planned exercise.

**Responders:** Akdaula held the lead, operator and recorder roles (individual project). The commands were run by an AI assistant through a script.

**Declaration:** "Campus Status 1.1.0 returns HTTP 503 on every request on the local lab host. Suspected cause: the incident configuration. Plan: roll back to 1.0.0."

## Impact

All 20 probe requests to `/api/status` returned HTTP 503 (0% availability). Only the local lab service was affected; there were no real users.

## Detection

Docker marked the container unhealthy and `deploy.sh` exited with code 1 at 11:18:26.232 UTC. The first HTTP 503 was recorded at **11:18:26.386 UTC**, which is the detection time used here.

## Release and configuration involved

Image `campus-status:1.1.0` with `deploy/incident.env`. It differs from `deploy/candidate.env` only in `DEMO_FAIL=1`.

## Timeline (UTC, 25 December 2026)

| Time | Event |
|---|---|
| 11:17:57.401 | Baseline 1.0.0 probe ends: 20/20 |
| 11:18:08.914 | Candidate 1.1.0 probe ends: 20/20 |
| 11:18:09.038 | Fault injection starts (`incident.env`) |
| 11:18:26.232 | Deployment script exits 1: container unhealthy |
| 11:18:26.386 | HTTP 503 observed; incident detected |
| 11:18:26.597 | Incident probe ends: 0/20 |
| 11:18:26.706 | Rollback to 1.0.0 starts |
| 11:18:35.697 | 1.0.0 container healthy |
| 11:18:35.955 | Recovery probe ends: 20/20; recovery verified |

## Root cause and contributing factors

- **Root cause:** the setting `DEMO_FAIL=1` makes the service return 503. The candidate used the same image ID and passed with `DEMO_FAIL=0`, and the incident container's startup log shows `"demo_fail": true`.
- **Contributing factors:** nothing reviews or blocks a risky setting before deployment, and Compose replaces the healthy container before the new one is proven ready.

The security gate passed for this image. A vulnerability scan checks known flaws in packages, not whether a configuration value breaks the service.

## Recovery and verification

`deploy.sh deploy/stable.env` restored version 1.0.0. The image ID matched the baseline (`sha256:25c31da8f103...`), the container was healthy and the new probe passed 20/20.

## Observed times

| Interval | Seconds |
|---|---|
| Injection start to detection | 17.348 |
| **Detection to verified recovery** | **9.569** |
| Injection start to verified recovery | 26.917 |

The rollback was scripted and started at once, so the recovery time excludes human decision time. A real response would take longer.

## Error budget used

20 failures in one batch against a budget of 1. Over all 80 requests, 20 failures against 4 allowed: five times the budget.

## Action items (proposed)

| Action | Owner | Due | Verification |
|---|---|---|---|
| Reject `DEMO_FAIL=1` outside the incident file in the configuration gate | Akdaula | Before any reuse | CI fails on a test change |
| Require a second reviewer for changes in `deploy/` | Akdaula | Before team use | Branch protection setting |
| Roll back automatically when `deploy.sh` or the probe fails | Akdaula | Before any reuse | Repeat this exercise |
| Start the new version next to the old one and switch after readiness | Akdaula | Before production use | No failed probes during a bad release |

## Limitations and evidence

This was one run on one machine with a short synthetic probe. Evidence: `evidence/timeline.txt`, `incident.*`, `recovery.*`, `project_result.html`.
