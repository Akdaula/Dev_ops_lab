# Defence outline

Slides: `docs/CSS6004_Presentation.pptx` (7 slides).

1. Scope and architecture.
2. Git/CI and automated tests.
3. Image build and declarative environment.
4. Security gates, scan/SBOM and risk decision.
5. Availability and error budget.
6. Incident, rollback and measured recovery.
7. Outcome, limitations, actions and individual contribution.

## Questions for the defence

**Which checks stop a release, and how do you know they ran?**
Unit tests, the configuration gate, `docker compose config`, the image build, the Trivy critical gate, and the deployment probe. Each is a step in CI run 51776455514 marked success, and the `ci-evidence` artifact contains the scan table, probe JSON and image ID. All steps passed in this project, so a blocked release was not demonstrated.

**Why is a tag weaker than an image digest? What changes on rebuilding?**
A tag is a name that can be moved to another image. A digest is computed from the content. A rebuild can pick up a newer `python:3.12-slim`, so the same tag may then point to a different image. The CI and local images of 1.0.0 already have different IDs.

**What is the difference between a health check, an SLI and an SLO?**
A health check answers "is this container working now?". An SLI is a measurement: here, HTTP 200 responses divided by attempts. An SLO is the target for it: at least 95% per batch of 20.

**Why did the candidate work at first but fail under the incident configuration?**
Same image, different setting: `DEMO_FAIL` changed from 0 to 1, and the code returns 503 when it is 1.

**How did you prove the rollback restored the known-good version?**
The image ID equals the baseline ID, the API returned version 1.0.0, the container was healthy, and a new probe passed 20/20.

**Which controls need strengthening in production?**
Pinned base digest, signed images, a registry, regular rescans and patching, branch protection with review, TLS and authentication, a real monitoring server with alert routing, and a rollout that keeps the old version running until the new one is ready.
