"""Run four actual application HTTP states without Docker.
Execute from the project root: python -m scripts.local_demo --output evidence/local_demo.
This isolates each state on a new ephemeral loopback port; it does not test Docker rollback.
"""
import argparse
import contextlib
import json
import subprocess
import sys
import threading
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen
from app.server import ServiceState, make_server


def request(url):
    try:
        with urlopen(url, timeout=2) as response:
            return response.status, response.read().decode()
    except HTTPError as response:
        with response:
            return response.code, response.read().decode()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    phases = [
        ("baseline", "1.0.0", False),
        ("candidate", "1.1.0", False),
        ("incident", "1.1.0", True),
        ("recovery", "1.0.0", False),
    ]
    for phase, version, fail in phases:
        state = ServiceState(version, fail)
        server = make_server("127.0.0.1", 0, state)
        base = f"http://127.0.0.1:{server.server_port}"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        with (out / f"{phase}.log").open("w", encoding="utf-8") as log, contextlib.redirect_stdout(log):
            thread.start()
            try:
                status, body = request(base + "/healthz")
                (out / f"{phase}-health.json").write_text(
                    json.dumps({"http_status": status, "body": json.loads(body)}, indent=2) + "\n",
                    encoding="utf-8",
                )
                result = subprocess.run(
                    [sys.executable, "scripts/probe.py", "--url", base + "/api/status",
                     "--count", "20", "--output", str(out / f"{phase}.json")],
                    capture_output=True, text=True, check=False,
                )
                if result.returncode not in (0, 1):
                    raise RuntimeError(result.stderr or result.stdout)
                _, metrics = request(base + "/metrics")
                (out / f"{phase}-metrics.txt").write_text(metrics, encoding="utf-8")
            finally:
                server.shutdown()
                server.server_close()
                thread.join()
        probe = json.loads((out / f"{phase}.json").read_text())
        print(f"{phase:9} version={version} health={status} "
              f"success={probe['successful']}/{probe['requests']} "
              f"availability={probe['availability_pct']:.1f}% exit={result.returncode}")
        if status != (503 if fail else 200) or probe["successful"] != (0 if fail else 20):
            raise RuntimeError(f"Unexpected application behavior in {phase}; inspect evidence.")
    print("Local application behavior validated (not Docker or CI).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
