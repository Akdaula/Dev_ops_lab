"""Simple teaching configuration gate, not a general scanner or a secret detector."""
from pathlib import Path

def main():
    compose = Path("compose.yaml").read_text()
    dockerfile = Path("Dockerfile").read_text()
    requirements = [
        ("loopback-only binding", '"127.0.0.1:8080:8080"' in compose),
        ("read-only root", "read_only: true" in compose),
        ("no new privileges", "no-new-privileges:true" in compose),
        ("drop capabilities", "cap_drop:" in compose and "- ALL" in compose),
        ("non-root Dockerfile user", "USER 10001:10001" in dockerfile),
        ("health check", "healthcheck:" in compose),
        ("explicit app source", "COPY app/ ./app/" in dockerfile),
    ]
    for description, passed in requirements:
        print(f"{'PASS' if passed else 'FAIL'}: {description}")
    return 0 if all(passed for _, passed in requirements) else 1

if __name__ == "__main__":
    raise SystemExit(main())
