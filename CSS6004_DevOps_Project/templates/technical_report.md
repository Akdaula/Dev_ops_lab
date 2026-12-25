# CSS6004 Integrated DevOps Project — Campus Status

| Item | Value |
|---|---|
| Student | Akdaula (individual project) |
| Course | CSS6004 Introduction to DevOps, Narxoz University |
| Repository | https://github.com/Akdaula/Dev_ops_lab, folder `CSS6004_DevOps_Project/` |
| Release | Tag `v1.0.0`, commit `89c8259ecbd976e61f6894a85dfddc7fbf5e0530` |
| Date | 25 December 2026 |

**Result:** both releases passed the critical-vulnerability gate and ran normally. A deliberate configuration fault took availability to 0%. Rolling back to the original 1.0.0 image restored service 9.6 seconds after detection. Overall availability was 75%, below the 95% target, as the exercise intends.

## Architecture, requirements and constraints

Campus Status is one stateless Python service with no third-party packages. It must be tested, scanned, deployed from declared configuration, measured and recoverable.

```
Developer -> Git branch -> pull request -> main / tag v1.0.0
                              |
                              v
GitHub Actions: tests -> config gate -> build -> Trivy critical gate
                -> disposable deployment -> 20-request probe -> artifact
                              |
                              v  local release decision
deploy.sh + deploy/*.env -> Docker Compose -> campus-status container
                                              127.0.0.1:8080
                                              /healthz  /api/status  /metrics
                              |
                              v
        incident.env (DEMO_FAIL=1) -> detect -> stable.env -> verify
```

| Decision | Benefit | Trade-off |
|---|---|---|
| Docker Compose on one host | Simple and repeatable | No high availability; a replacement causes a short outage |
| Version set at build time | One code base, two identifiable releases | The two releases do not differ in behaviour |
| Fault set by configuration | Safe, reversible incident | Does not test a real code defect |
| Manual local release | The gate is reviewed first | CI does not deploy to this machine |

Environment: macOS 26.6.2 (arm64), Docker 29.8.0, Compose 5.5.1, Git 2.50.1, Python 3.14.3 locally and 3.12 in the image and CI, Trivy 0.77.0.

## Git and CI

The starter was imported in commit `7db8b9e`. Documentation was written on `feature/lab-documentation`, opened as [pull request 3](https://github.com/Akdaula/Dev_ops_lab/pull/3) and merged with `--no-ff` after CI passed. No peer review took place because this is an individual project. The repository also holds an earlier course lab, whose history is preserved.

Two changes were made to the supplied workflow: it was moved to the repository root, where GitHub requires it, and all four actions were pinned to full commit SHAs.

| Pipeline step | Result in run 51776455514 |
|---|---|
| Unit tests (5) and configuration gate (7 checks) | Passed |
| Image build | Passed; image ID recorded |
| Trivy critical gate | Passed; 0 critical |
| Disposable deployment and probe | Healthy; 20/20 |
| Evidence artifact and cleanup | Uploaded; cleaned up |

Runs on commit `89c8259`: [main](https://github.com/Akdaula/Dev_ops_lab/actions/runs/51776455514) and [tag v1.0.0](https://github.com/Akdaula/Dev_ops_lab/actions/runs/51776459066). All runs passed, so this project does not include an example of the pipeline blocking a release.

## Container and environment automation

| Release | Image ID |
|---|---|
| 1.0.0 | `sha256:25c31da8f10368976d8b748b091704d8ca9c539972ea628343b97e31be35d45b` |
| 1.1.0 | `sha256:29821dcb9bf2d8bc1c0aa5681f72748a12579b61d956636f093f505ecadbdf0f` |

Base image digest at build time: `python@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76`. The CI image of 1.0.0 has a different ID because the runner builds its own copy.

`compose.yaml` describes the service, and three env files choose the image and fault flag. `scripts/deploy.sh` accepts only those files, validates the configuration and waits up to 45 seconds for a healthy container.

Runtime restrictions: UID 10001 instead of root, read-only root filesystem, all Linux capabilities dropped, no privilege escalation, and a port bound to `127.0.0.1` only.

**Reproducibility:** a fresh clone of tag `v1.0.0` passed the tests, configuration gate, deployment and probe (20/20). This was a self-check, and it reused the local 1.0.0 image instead of rebuilding it.

## DevSecOps

Both images were scanned on 25 December 2026 with Trivy 0.77.0 (database updated 07:10 UTC that day).

| Image | Critical | High | Gate | SBOM components |
|---|---|---|---|---|
| 1.0.0 | 0 | 53 entries, 16 CVEs | Passed (exit 0) | 89 |
| 1.1.0 | 0 | 53 entries, 16 CVEs | Passed (exit 0) | 89 |

One CVE can affect several packages, which is why there are more entries than CVEs. All high findings come from Debian packages in the base image, and none had a fixed version listed on the scan date.

| Component | High CVEs | Assessment |
|---|---|---|
| glibc | 1 | Used by Python itself; first to patch |
| SQLite | 6 | Service uses no database |
| util-linux | 4 | Tools not called; container has no capabilities |
| ncurses, systemd, acl, dpkg, perl | 5 | Not used by the service at run time |

These assessments are reasoned from the code and configuration; no exploit testing was done.

**Decision:** both images are accepted for this local lab only. They are **not** production-ready while the high findings are open. The full register is in `security_findings.csv`.

**Proposed supply-chain improvement:** pin the base image by digest, update it through reviewed pull requests, and rescan on a schedule. No credentials are used by the project or stored in it.

## Reliability and controlled incident

- **SLI:** HTTP 200 responses divided by all probe requests.
- **SLO:** at least 95% in each batch of 20.
- **Error budget:** floor(20 x 0.05) = 1 failed request per batch.

| Phase | Version | Success | Availability | Budget used | SLO |
|---|---|---|---|---|---|
| Baseline | 1.0.0 | 20/20 | 100% | 0 of 1 | Pass |
| Candidate | 1.1.0 | 20/20 | 100% | 0 of 1 | Pass |
| Incident | 1.1.0 | 0/20 | 0% | 20 of 1 | Fail |
| Recovery | 1.0.0 | 20/20 | 100% | 0 of 1 | Pass |
| **Combined** | — | **60/80** | **75%** | **20 of 4** | **Fail** |

| Time (UTC) | Event |
|---|---|
| 11:18:09.038 | Fault injection starts |
| 11:18:26.232 | Deployment exits 1; container unhealthy |
| 11:18:26.386 | HTTP 503 observed: incident detected |
| 11:18:26.706 | Rollback starts |
| 11:18:35.955 | Recovery probe passes: recovery verified |

**Detection to verified recovery took 9.569 seconds.** The rollback was scripted and started at once, so this excludes the time a person would need to decide.

The cause was `DEMO_FAIL=1`: the same image passed with the flag off, and the startup log of the failed container shows `"demo_fail": true`. The security gate could not catch this, because it looks for vulnerable packages and not for harmful settings.

## Improvement and operational readiness

The runbook covers deployment, incident handling, rollback and cleanup. The proposed dashboard shows availability, API error ratio, service health and recovery time. The Prometheus rule alerts when more than 5% of API requests fail. Its syntax passed `promtool`, but no Prometheus server was deployed, so it is a design.

The service stores no data, so there is no database backup. The optional image export was not performed.

Main improvements, from the postmortem:

1. Block `DEMO_FAIL=1` in the configuration gate outside the incident file.
2. Require review for changes in `deploy/`.
3. Roll back automatically when a deployment or probe fails.
4. Keep the old version running until the new one is ready.

## Final project result

`evidence/project_result.html`, generated from the four probe files, shows 60/80 successful requests. The restored container used the same image ID as the baseline (`sha256:25c31da8f103...`), reported version 1.0.0 and passed a new probe. The known-good release was therefore restored.

## Conclusions and limitations

The project delivers a traceable release, automated checks, a security decision, measured availability and a verified rollback.

- Each phase was one batch of 20 quick requests on one machine. This is not a production SLA or a load test.
- Replacing the container causes a short outage that the probes do not measure, because they run only before and after each deployment.
- The incident was planned and its cause was known in advance.
- Peer review, production deployment, a live Prometheus server and image restore were not performed.

## Sources and acknowledgement

- Application code, scripts and document templates: CSS6004 starter package by the course lecturer. Files in `reference/` are the lecturer's examples, not results of this project.
- Documentation: [Docker Compose](https://docs.docker.com/compose/), [GitHub Actions](https://docs.github.com/en/actions), [Trivy](https://trivy.dev/), [Prometheus](https://prometheus.io/docs/).
- **AI assistance:** Claude Code (Anthropic) ran the commands, adapted the workflow, and drafted this report, the registers, the runbook, the postmortem and the slides. All measurements come from actual runs on the student's computer and GitHub Actions.
