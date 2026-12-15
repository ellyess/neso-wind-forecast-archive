"""Save each vintage of NESO's 14-day operational metered wind forecast.

NESO replaces the national and wind-farm-level files every day and keeps no
history, so a vintage that is not saved on the day is gone. This script saves
each vintage once, untouched and gzip-compressed, under data/, with a manifest
line (fetch time, row count, checksum). Standard library only, so it runs on a
bare GitHub Actions runner. NESO reissues the forecast about hourly, so it runs
hourly; the large wind-farm file is kept only a couple of times a day.

The same logic lives in the gb-wind-bench repo (gbwindbench.clients.neso_wind14),
which runs on a laptop. This copy is the independent second fetcher. The two
write the same file layout, so the archives can be merged by vintage.

Data: NESO Open Data Licence. Supported by National Energy SO Open Data.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

CKAN_API = "https://api.neso.energy/api/3/action"
DATASET = "14-days-ahead-operational-metered-wind-forecasts"
MIN_SECONDS_BETWEEN_REQUESTS = 1.0  # NESO's API guidance
TIMEOUT_SECONDS = 120
MAX_ATTEMPTS = 4
BACKOFF_BASE_SECONDS = 5
# NESO reissues the forecast about hourly. Every national file is kept (6 kB each).
# The wind-farm file is 2.2 MB, so it is kept only when the last one saved is at
# least this many hours older.
UNIT_MIN_HOURS_BETWEEN_VINTAGES = 11.5
ROOT = Path(__file__).parent / "data"

_last_request = 0.0


def get(url: str) -> bytes:
    global _last_request
    error = "no attempt made"
    for attempt in range(MAX_ATTEMPTS):
        if attempt:
            time.sleep(BACKOFF_BASE_SECONDS * 2 ** (attempt - 1))
        gap = MIN_SECONDS_BETWEEN_REQUESTS - (time.monotonic() - _last_request)
        if gap > 0:
            time.sleep(gap)
        _last_request = time.monotonic()
        request = urllib.request.Request(url, headers={"User-Agent": "neso-wind-archive"})
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                return response.read()
        except (urllib.error.URLError, TimeoutError) as exc:
            error = repr(exc)
    raise RuntimeError(f"{url}: {error} after {MAX_ATTEMPTS} attempts")


def vintage(last_modified: str) -> str:
    digits = re.sub(r"[^0-9]", "", last_modified.split(".")[0])
    if len(digits) != 14:
        raise ValueError(f"unexpected last_modified: {last_modified!r}")
    return f"{digits[:8]}T{digits[8:]}Z"


def vintage_time(name: str) -> datetime:
    return datetime.strptime(name.removesuffix(".csv.gz"), "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)


def unit_is_due(target: Path) -> bool:
    earlier = sorted(p.name for p in target.parent.glob("*.csv.gz"))
    if not earlier:
        return True
    hours = (vintage_time(target.name) - vintage_time(earlier[-1])).total_seconds() / 3600
    return hours >= UNIT_MIN_HOURS_BETWEEN_VINTAGES


def main() -> int:
    payload = json.loads(get(f"{CKAN_API}/package_show?id={DATASET}"))
    if not payload.get("success"):
        raise RuntimeError("portal reported failure")
    stamp = datetime.now(UTC).isoformat(timespec="seconds")
    saved = 0
    for item in payload["result"]["resources"]:
        kind = "unit" if "windfarm" in item["name"].lower() else "national"
        target = ROOT / kind / f"{vintage(item['last_modified'])}.csv.gz"
        if target.exists():
            continue
        if kind == "unit" and not unit_is_due(target):
            continue
        body = get(item["url"])
        if not (body.lstrip()[:1] == b'"' and b"Wind_Forecast" in body[:400]):
            raise RuntimeError(f"{item['url']}: response is not the expected CSV")
        target.parent.mkdir(parents=True, exist_ok=True)
        # mtime=0 keeps the compressed bytes identical for identical input.
        target.write_bytes(gzip.compress(body, mtime=0))
        row = {
            "fetched_at": stamp,
            "kind": kind,
            "vintage": target.name.removesuffix(".csv.gz"),
            "resource_id": item["id"],
            "source_url": item["url"],
            "rows": body.count(b"\n") - 1,
            "bytes_raw": len(body),
            "sha256_raw": hashlib.sha256(body).hexdigest(),
            "file": str(target.relative_to(ROOT)),
        }
        with (ROOT / "manifest.jsonl").open("a") as manifest:
            manifest.write(json.dumps(row) + "\n")
        print(f"{stamp} saved {row['file']} ({row['rows']} rows)")
        saved += 1
    if not saved:
        print(f"{stamp} nothing new")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, ValueError) as exc:
        print(f"FAILED {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
