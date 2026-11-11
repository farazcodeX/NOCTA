"""Bounded local metadata load and PostgreSQL plan evidence; never production capacity."""

import argparse
import json
import os
import socket
import signal
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import psycopg
from psycopg import sql

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nocta.config import load_local_env

ROOT = Path(__file__).resolve().parents[1]


def proc_stats(pid):
    pids = [pid]
    child = Path(f"/proc/{pid}/task/{pid}/children")
    if child.exists():
        pids.extend(int(n) for n in child.read_text().split())
    cpu = 0
    rss = 0
    for value in pids:
        try:
            fields = Path(f"/proc/{value}/stat").read_text().split()
            cpu += int(fields[13]) + int(fields[14])
            rss += int(fields[23]) * os.sysconf("SC_PAGE_SIZE")
        except (OSError, IndexError, ValueError):
            pass
    return cpu / os.sysconf("SC_CLK_TCK"), rss


def seed():
    import django

    django.setup()
    from django.contrib.auth import get_user_model
    from apps.catalog.models import Track
    from apps.audio.models import AudioAsset
    from django.utils import timezone

    owner = get_user_model().objects.create_user(
        username="local-benchmark", email="benchmark@example.test"
    )
    rows = Track.objects.bulk_create(
        [
            Track(
                owner=owner,
                title=f"Quartz synthetic music {i}",
                visibility="public",
                status="published",
                published_at=timezone.now(),
            )
            for i in range(500)
        ]
    )
    AudioAsset.objects.bulk_create(
        [
            AudioAsset(
                track=t,
                original_key="metadata-only-benchmark",
                original_bytes=0,
                reserved_bytes=0,
                duration=1,
                state="ready",
            )
            for t in rows
        ]
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", action="store_true")
    parser.add_argument("--output", type=Path, default=ROOT / "var/performance.json")
    parser.add_argument("--plans", type=Path, default=ROOT / "var/query-plans.json")
    args = parser.parse_args()
    if args.seed:
        seed()
        return 0
    load_local_env(ROOT / ".env")
    db = "nocta_perf_" + uuid.uuid4().hex[:10]
    admin = psycopg.connect(
        dbname=os.getenv("POSTGRES_DB", "nocta"),
        user=os.environ["POSTGRES_USER"],
        password=os.environ.get("POSTGRES_PASSWORD", ""),
        host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        autocommit=True,
    )
    admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(db)))
    server = None
    try:
        env = {
            **os.environ,
            "POSTGRES_DB": db,
            "DJANGO_SETTINGS_MODULE": "nocta.settings.test",
            "NOCTA_RATE_DISCOVERY": "1000/minute",
        }
        subprocess.run(
            [sys.executable, "manage.py", "migrate", "--noinput"],
            env=env,
            cwd=ROOT,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        plans = subprocess.run(
            [sys.executable, "scripts/verify_search_plans.py"],
            env=env,
            cwd=ROOT,
            check=True,
            capture_output=True,
        )
        args.plans.parent.mkdir(parents=True, exist_ok=True)
        args.plans.write_bytes(plans.stdout)
        subprocess.run(
            [sys.executable, __file__, "--seed"], env=env, cwd=ROOT, check=True, capture_output=True
        )
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        with tempfile.TemporaryFile() as logs:
            timing = Path(tempfile.mkdtemp(prefix="nocta-benchmark-timing-"))
            time_binary = os.getenv("NOCTA_TIME_BINARY") or shutil.which("/usr/bin/time")
            if not time_binary:
                raise RuntimeError("GNU time is required for measured process-family CPU/RSS")
            pidfile = timing / "gunicorn.pid"
            server = subprocess.Popen(
                [
                    time_binary,
                    "-f",
                    "%U %S %M",
                    "-o",
                    str(timing / "usage"),
                    sys.executable,
                    "-m",
                    "gunicorn",
                    "-c",
                    "deploy/gunicorn.conf.py",
                    "nocta.wsgi:application",
                    "--bind",
                    f"127.0.0.1:{port}",
                    "--workers",
                    "1",
                    "--pid",
                    str(pidfile),
                ],
                env=env,
                cwd=ROOT,
                stdout=logs,
                stderr=logs,
            )
            base = f"http://127.0.0.1:{port}"
            for _ in range(80):
                try:
                    with urllib.request.urlopen(
                        base + "/api/v1/health/live/", timeout=2
                    ) as response:
                        if response.status == 200:
                            break
                except OSError:
                    time.sleep(0.1)
            else:
                raise RuntimeError("Benchmark server did not start")
            cpu_before, _ = proc_stats(int(pidfile.read_text()))
            start = time.perf_counter()
            paths = [
                "/api/v1/health/live/",
                "/api/v1/discovery/tracks/?mode=recent",
                "/api/v1/search/?q=quartz&type=track",
            ]

            def request(index):
                t = time.perf_counter()
                try:
                    with urllib.request.urlopen(base + paths[index % 3], timeout=15) as response:
                        response.read()
                        ok = response.status == 200
                except OSError:
                    ok = False
                return (time.perf_counter() - t) * 1000, ok

            with ThreadPoolExecutor(max_workers=4) as executor:
                results = list(executor.map(request, range(180)))
            elapsed = time.perf_counter() - start
            cpu_after, rss = proc_stats(int(pidfile.read_text()))
            os.kill(int(pidfile.read_text()), signal.SIGTERM)
            server.wait(timeout=10)
            measured = [float(n) for n in (timing / "usage").read_text().split()]
            shutil.rmtree(timing)
            latencies = sorted(r[0] for r in results)

            def percentile(q):
                return round(latencies[min(len(latencies) - 1, int(q * (len(latencies) - 1)))], 3)

            stats = admin.execute(
                "SELECT numbackends,xact_commit,xact_rollback,blks_read,blks_hit FROM pg_stat_database WHERE datname=%s",
                (db,),
            ).fetchone()
            report = {
                "scope": "Controlled local metadata measurement, not production capacity",
                "synthetic_tracks": 500,
                "requests": len(results),
                "concurrency": 4,
                "gunicorn_workers": 1,
                "seconds": round(elapsed, 3),
                "requests_per_second": round(len(results) / elapsed, 3),
                "p50_ms": percentile(0.5),
                "p95_ms": percentile(0.95),
                "p99_ms": percentile(0.99),
                "errors": sum(not r[1] for r in results),
                "server_cpu_seconds_observed": round(measured[0] + measured[1], 3),
                "server_cpu_scope": "GNU time process family, including startup/shutdown",
                "server_max_rss_bytes_reported": int(measured[2] * 1024),
                "server_rss_bytes_observed": rss,
                "database_observed": dict(
                    zip(["connections", "commits", "rollbacks", "blocks_read", "blocks_hit"], stats)
                ),
                "queue_behavior": "No processing jobs in metadata benchmark; real worker and lease/concurrency behavior tested separately in workflow/native/container suites",
                "throttle_override": "discovery=1000/minute in disposable test settings only",
            }
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
            print(json.dumps(report, sort_keys=True))
            if report["errors"]:
                return 1
    finally:
        if server and server.poll() is None:
            if "pidfile" in locals() and pidfile.exists():
                os.kill(int(pidfile.read_text()), signal.SIGTERM)
            else:
                server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
        admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(db)))
        admin.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
