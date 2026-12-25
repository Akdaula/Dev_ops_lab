# CSS6004 — Campus Status DevOps Project
Campus Status is an original, stateless, dependency-free Python training service. All failure injection is confined to this local exercise; never target a production service.

Extract the archive and open the supplied Word instructions. Use Bash on Linux/macOS or WSL2 with approved Docker integration. Install Git, Python 3.12, Docker with Compose v2, curl, and Trivy separately. A GitHub repository is optional if the instructor approves local CI evidence. Do not use production credentials.

From this directory:
```sh
python -m unittest discover -s tests -v
python scripts/check_config.py
docker build --build-arg APP_VERSION=1.0.0 -t campus-status:1.0.0 .
docker build --build-arg APP_VERSION=1.1.0 -t campus-status:1.1.0 .
bash scripts/deploy.sh deploy/stable.env
python scripts/probe.py --output evidence/baseline.json
```
Read the Word guide for security scanning, approved release, deliberate failure, rollback, and submission. The two images contain the same training code; their build-time version differs. The incident is injected only by the explicit DEMO_FAIL=1 configuration. All requests are local. The supplied expected outcomes are not student-generated evidence.

References: https://docs.docker.com/compose/ ; https://docs.github.com/en/actions ; https://trivy.dev/ ; https://prometheus.io/docs/

## Team, owner and architecture
- **Team:** Akdaula (individual project)
- **Project owner:** Akdaula (GitHub: `Akdaula`)
- **Repository:** https://github.com/Akdaula/Dev_ops_lab, folder `CSS6004_DevOps_Project/`

Campus Status is one stateless Python HTTP service in a non-root, read-only container, published only on `127.0.0.1:8080`. It exposes `/healthz`, `/api/status` and `/metrics`, and writes JSON logs. Two image releases (1.0.0 and 1.1.0) share the same code. `deploy/*.env` selects the image and the fault flag, and `scripts/deploy.sh` applies that choice with Docker Compose.

Each push runs the GitHub Actions workflow `.github/workflows/campus-status-ci.yml`, stored at the repository root because GitHub only reads workflows from there: unit tests, configuration gate, image build, critical-vulnerability gate, disposable deployment, 20-request probe and evidence upload. Releases are deployed locally by hand after the gate is reviewed.

## Quick application proof (no Docker required)
Run from the project directory:
```sh
python -m scripts.local_demo --output evidence/local_demo
python scripts/build_report.py --input evidence/local_demo --output evidence/local_demo/project_result.html --source local-demo
```
Open the HTML locally. This is actual Python HTTP evidence, not a substitute for container/CI/scanner execution. The main Word instructions lead through the full Compose workflow to create your own final dashboard.
