"""External synthetic HTTP probe. Exit 0 when measured availability meets target."""
import argparse
import datetime
import json
import time
from pathlib import Path
from urllib.request import urlopen
from urllib.error import HTTPError, URLError


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://127.0.0.1:8080/api/status")
    p.add_argument("--count", type=int, default=20)
    p.add_argument("--target", type=float, default=95.0)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    if a.count < 1 or not 0 <= a.target <= 100:
        p.error("count must be positive; target must be 0-100")
    records = []
    for _ in range(a.count):
        start = time.monotonic()
        stamp = utc()
        try:
            with urlopen(a.url, timeout=2) as response:
                status = response.status
        except HTTPError as e:
            status = e.code
            e.close()
        except (URLError, TimeoutError, OSError):
            status = 0
        records.append({"utc": stamp, "http_status": status,
                        "latency_ms": round((time.monotonic() - start) * 1000, 2)})
    good = sum(row["http_status"] == 200 for row in records)
    ratio = 100 * good / a.count
    result = {"url": a.url, "requests": a.count, "successful": good,
              "failed": a.count - good, "availability_pct": round(ratio, 2),
              "target_pct": a.target,
              "passes": ratio >= a.target, "samples": records}
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "samples"}, indent=2))
    return 0 if result["passes"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
