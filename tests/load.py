"""Measure 54 synthetic portals on a running Compose stack, then test recovery.

Called by scripts/acceptance.sh. Periods run back to back instead of six hours apart.
"""

import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx2

ROOT = Path(__file__).resolve().parents[1]
PRODUCTION = str(ROOT / "scripts" / "production.sh")
SERVICES = ["postgres", "api", "scheduler", "worker", "web"]
SOURCES = 54
SIX_HOURS = 6 * 3600


def production(*arguments: str, **options) -> str:
    return subprocess.run(
        [PRODUCTION, *arguments], check=True, capture_output=True, text=True, **options
    ).stdout.strip()


def sql(query: str) -> str:
    return production(
        "compose", "exec", "-T", "postgres", "psql", "-U", "eproc", "-Atc", query
    )


def status() -> dict:
    return json.loads(production("status"))


class Containers:
    """Read memory and CPU directly from cgroup v2, which adds no load to the stack."""

    def __init__(self):
        self.peak = dict.fromkeys(SERVICES, 0)
        self.total_peak = 0
        self.find()

    def find(self) -> None:
        self.groups = {}
        for service in SERVICES:
            container = production("compose", "ps", "--quiet", "--no-trunc", service)
            self.groups[service] = Path(
                f"/sys/fs/cgroup/system.slice/docker-{container}.scope"
            )

    def sample(self) -> None:
        total = 0
        for service, group in self.groups.items():
            try:
                fields = dict(
                    line.split() for line in (group / "memory.stat").open().readlines()
                )
            except OSError:
                continue
            # Page cache can be reclaimed, so count only memory the processes hold.
            used = sum(
                int(fields[name]) for name in ("anon", "shmem", "kernel", "sock")
            )
            self.peak[service] = max(self.peak[service], used)
            total += used
        self.total_peak = max(self.total_peak, total)

    def cpu_seconds(self) -> float:
        return sum(
            int((group / "cpu.stat").read_text().split()[1]) / 1e6
            for group in self.groups.values()
        )

    def oom_kills(self) -> int:
        return sum(
            int((group / "memory.events").read_text().split("oom_kill ")[1].split()[0])
            for group in self.groups.values()
        )


def restarts() -> int:
    containers = production("compose", "ps", "--quiet", "worker").split()
    output = subprocess.run(
        ["docker", "inspect", "--format", "{{.RestartCount}}", *containers],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return int(output)


def wait_until(condition, seconds: float, message: str) -> None:
    deadline = time.monotonic() + seconds
    while not condition():
        if time.monotonic() > deadline:
            raise AssertionError(message)
        time.sleep(1)


def drain(client, containers, latencies: list[float], during=None) -> dict:
    """Wait for one period to finish while a visitor keeps searching."""
    started = time.monotonic()
    cpu = containers.cpu_seconds()
    oldest = 0
    while True:
        begin = time.perf_counter()
        response = client.get(
            "/api/tenders", params={"q": "papan", "page_size": 20, "sort": "deadline"}
        )
        latencies.append(time.perf_counter() - begin)
        assert response.status_code == 200, response.text
        containers.sample()
        elapsed = time.monotonic() - started
        if during and during(elapsed):
            during = None
        if int(elapsed) % 5 == 0:
            current = status()
            oldest = max(oldest, current["oldest_queued_seconds"])
            if current["queued"] == 0 and during is None:
                break
        assert elapsed < SIX_HOURS
        time.sleep(1)
    return {
        "seconds": round(elapsed),
        "oldest_queued_seconds": oldest,
        "cpu_seconds": round(containers.cpu_seconds() - cpu, 1),
    }


def kill_worker_during_check(elapsed: float) -> bool:
    """Kill Python with SIGKILL while it holds a job. Docker must restart the container."""
    if elapsed < 60 or status()["running"] == 0:
        return False
    subprocess.run(
        [PRODUCTION, "compose", "exec", "-T", "worker", "python", "-c"]
        + [
            "import os, pathlib\n"
            "for p in pathlib.Path('/proc').glob('[0-9]*/cmdline'):\n"
            "    if p.read_bytes().startswith(b'python\\0-m\\0app.worker'):\n"
            "        os.kill(int(p.parent.name), 9)"
        ],
        capture_output=True,
    )
    wait_until(lambda: restarts() >= 1, 30, "Docker did not restart the worker")
    return True


def assert_consistent(periods: int) -> None:
    # One check per source and period. Interruptions must neither lose nor repeat one.
    counts = sql(
        "SELECT DISTINCT n FROM (SELECT count(*) n FROM tender_checks GROUP BY source_id) c"
    )
    assert counts == str(periods), counts
    assert sql("SELECT count(DISTINCT source_id) FROM tender_checks") == str(SOURCES)
    duplicates = sql(
        "SELECT count(*) FROM (SELECT 1 FROM tenders t JOIN tender_versions v"
        " ON v.tender_id = t.id GROUP BY t.source_id, v.payload->>'code'"
        " HAVING count(DISTINCT t.id) > 1) d"
    )
    assert duplicates == "0", duplicates
    assert sql("SELECT count(*) FROM tenders WHERE source_id IS NULL") == "0"


def main(output: str, identity: str) -> None:
    base_url = os.environ["E2E_BASE_URL"]
    client = httpx2.Client(
        base_url=base_url, verify=False, trust_env=False, timeout=30.0
    )
    login = {"password": os.environ["E2E_PASSWORD"]}
    client.post("/api/session", json=login).raise_for_status()
    containers = Containers()
    latencies: list[float] = []
    periods = []

    for number in range(1, SOURCES + 1):
        response = client.post(
            "/api/sources", json={"url": f"http://portal-{number:02}.uji.example/"}
        )
        assert response.status_code == 201, response.text
    for period in range(1, 4):
        if period > 1:
            sql("UPDATE source_schedules SET next_at = now()")
            wait_until(
                lambda: status()["queued"] > 0, 60, "Scheduler did not queue anything"
            )
        during = kill_worker_during_check if period == 2 else None
        periods.append(drain(client, containers, latencies, during))
        print(f"Periode {period}: {periods[-1]}", file=sys.stderr, flush=True)
        assert_consistent(period)

    # Assessments use the local simulation, beside the source checks.
    wait_until(
        lambda: client.get("/api/ai").json()["pending"] == 0, 600, "Analyses remain"
    )
    final = status()
    ordered = sorted(latencies)
    result = {
        "periods": periods,
        "memory_peak_mib": {
            name: round(value / 2**20) for name, value in containers.peak.items()
        },
        "memory_peak_total_mib": round(containers.total_peak / 2**20),
        "oom_kills": containers.oom_kills(),
        "search_ms": {
            "samples": len(ordered),
            "median": round(statistics.median(ordered) * 1000),
            "p95": round(ordered[int(len(ordered) * 0.95)] * 1000),
            "max": round(ordered[-1] * 1000),
        },
        "results": sql(
            "SELECT string_agg(status || '=' || n, ' ' ORDER BY status) FROM"
            " (SELECT status, count(*) n FROM tender_checks GROUP BY status) s"
        ),
        "status": final,
    }

    production("compose", "stop", "worker", "scheduler")
    before = status()
    with tempfile.TemporaryDirectory() as folder:
        started = time.monotonic()
        backup = production("backup", folder)
        result["backup"] = {
            "seconds": round(time.monotonic() - started, 1),
            "bytes": Path(backup).stat().st_size,
        }
        started = time.monotonic()
        restored = json.loads(production("verify", backup, identity))
        result["restore_seconds"] = round(time.monotonic() - started, 1)
        for name in ("sources", "scheduled", "queued", "tenders", "tender_versions"):
            assert restored[name] == before[name], (name, restored, before)

    # Removing every container must keep the data, the schedule and the password.
    listing = client.get("/api/tenders", params={"page_size": 100}).json()
    production("compose", "down")
    production("compose", "up", "-d", "--wait")
    port = production("compose", "port", "web", "443")
    with httpx2.Client(
        base_url=f"https://{port}", verify=False, trust_env=False
    ) as again:
        again.post("/api/session", json=login).raise_for_status()
        assert (
            again.get("/api/tenders", params={"page_size": 100}).json()["items"]
            == listing["items"]
        )
        detail = listing["items"][0]["id"]
        assert '<div id="root">' in again.get(f"/tenders/{detail}").text
    time.sleep(35)
    assert status()["queued"] == 0
    assert_consistent(3)

    Path(output).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main(*sys.argv[1:])
