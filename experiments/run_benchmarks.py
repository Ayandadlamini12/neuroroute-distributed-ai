"""Live benchmark & verification suite against the running NeuroRoute Docker Compose cluster."""

from __future__ import annotations

import json
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE_DIR = ROOT / "evidence"
FIG_DIR = EVIDENCE_DIR / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

GATEWAY_URL = "http://127.0.0.1:8000"

SAMPLE_TEXTS = [
    "server cpu spike high latency timeout detected on node",
    "unauthorized login attempt blocked invalid bearer token",
    "quarterly revenue growth exceeded forecast by 12 percent",
    "patient heart rate variability normal resting baseline",
    "database connection pool exhausted retry failed",
]


def wait_for_gateway(timeout_sec: float = 30.0) -> None:
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        try:
            r = httpx.get(f"{GATEWAY_URL}/health", timeout=2.0, trust_env=False)
            if r.status_code == 200:
                p = httpx.post(f"{GATEWAY_URL}/api/telemetry/probe", timeout=3.0, trust_env=False)
                if p.status_code == 200:
                    workers = p.json().get("workers", [])
                    if workers and all(w.get("healthy") for w in workers):
                        return
        except Exception:
            pass
        time.sleep(0.5)
    raise RuntimeError(f"Gateway/workers at {GATEWAY_URL} did not become ready within {timeout_sec}s.")


def register_or_login(username: str, password: str, consent: bool = True) -> str:
    with httpx.Client(timeout=5.0, trust_env=False) as client:
        r = client.post(
            f"{GATEWAY_URL}/api/register",
            json={"username": username, "password": password, "consent_granted": consent},
        )
        if r.status_code == 409:
            r = client.post(
                f"{GATEWAY_URL}/api/login",
                json={"username": username, "password": password},
            )
            r.raise_for_status()
            token = r.json()["token"]
            client.post(
                f"{GATEWAY_URL}/api/consent",
                json={"granted": consent},
                headers={"Authorization": f"Bearer {token}"},
            )
            return token
        r.raise_for_status()
        return r.json()["token"]


def run_scheduling_benchmark(token: str, requests_per_strategy: int = 40, concurrency: int = 4) -> dict:
    strategies = ["round_robin", "least_connections", "ucb1"]
    results: dict[str, dict] = {}
    headers = {"Authorization": f"Bearer {token}"}

    for strategy in strategies:
        latencies: list[float] = []
        worker_counts: dict[str, int] = {}

        def one_call(idx: int) -> tuple[str, float]:
            with httpx.Client(timeout=10.0, trust_env=False) as client:
                r = client.post(
                    f"{GATEWAY_URL}/api/predict",
                    json={"text": SAMPLE_TEXTS[idx % len(SAMPLE_TEXTS)], "strategy": strategy},
                    headers=headers,
                )
                r.raise_for_status()
                d = r.json()
                return d["worker_id"], float(d["latency_ms"])

        t0 = time.perf_counter()
        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            for wid, lat in pool.map(one_call, range(requests_per_strategy)):
                latencies.append(lat)
                worker_counts[wid] = worker_counts.get(wid, 0) + 1
        elapsed = time.perf_counter() - t0

        results[strategy] = {
            "requests": requests_per_strategy,
            "elapsed_sec": round(elapsed, 3),
            "throughput_rps": round(requests_per_strategy / elapsed, 2),
            "avg_latency_ms": round(float(np.mean(latencies)), 2),
            "p95_latency_ms": round(float(np.percentile(latencies, 95)), 2),
            "worker_distribution": worker_counts,
        }
        print(
            f"[Scheduling:{strategy:17s}] avg={results[strategy]['avg_latency_ms']:6.2f} ms | "
            f"p95={results[strategy]['p95_latency_ms']:6.2f} ms | "
            f"tput={results[strategy]['throughput_rps']:5.2f} req/s | dist={worker_counts}"
        )

    return results


def run_concurrency_benchmark(token: str) -> dict:
    headers = {"Authorization": f"Bearer {token}"}
    levels = [1, 2, 4, 8]
    reqs_each = 32
    out: dict[str, dict] = {}

    for conc in levels:
        latencies: list[float] = []

        def one_call(idx: int) -> float:
            with httpx.Client(timeout=10.0, trust_env=False) as client:
                r = client.post(
                    f"{GATEWAY_URL}/api/predict",
                    json={"text": SAMPLE_TEXTS[idx % len(SAMPLE_TEXTS)], "strategy": "ucb1"},
                    headers=headers,
                )
                r.raise_for_status()
                return float(r.json()["latency_ms"])

        t0 = time.perf_counter()
        with ThreadPoolExecutor(max_workers=conc) as pool:
            latencies = list(pool.map(one_call, range(reqs_each)))
        elapsed = time.perf_counter() - t0
        out[str(conc)] = {
            "concurrency": conc,
            "requests": reqs_each,
            "elapsed_sec": round(elapsed, 3),
            "throughput_rps": round(reqs_each / elapsed, 2),
            "avg_latency_ms": round(float(np.mean(latencies)), 2),
        }
        print(
            f"[Concurrency={conc}] tput={out[str(conc)]['throughput_rps']:5.2f} req/s | "
            f"avg={out[str(conc)]['avg_latency_ms']:6.2f} ms | elapsed={elapsed:.3f}s"
        )
    return out


def run_failover_experiment(token: str) -> dict:
    headers = {"Authorization": f"Bearer {token}"}
    before_telem = httpx.get(f"{GATEWAY_URL}/api/telemetry", timeout=5.0, trust_env=False).json()
    before_failovers = before_telem["failover_count"]

    print("[Failover] Stopping container 'neuroroute-worker-1' mid-experiment...")
    subprocess.run(["docker", "stop", "neuroroute-worker-1"], check=True, capture_output=True)
    time.sleep(1.0)

    successes = 0
    workers_used: dict[str, int] = {}
    with httpx.Client(timeout=10.0, trust_env=False) as client:
        for i in range(12):
            r = client.post(
                f"{GATEWAY_URL}/api/predict",
                json={"text": SAMPLE_TEXTS[i % len(SAMPLE_TEXTS)], "strategy": "ucb1"},
                headers=headers,
            )
            if r.status_code == 200:
                successes += 1
                wid = r.json()["worker_id"]
                workers_used[wid] = workers_used.get(wid, 0) + 1

    after_telem = httpx.get(f"{GATEWAY_URL}/api/telemetry", timeout=5.0, trust_env=False).json()
    print("[Failover] Restarting container 'neuroroute-worker-1'...")
    subprocess.run(["docker", "start", "neuroroute-worker-1"], check=True, capture_output=True)
    time.sleep(2.0)

    res = {
        "submitted": 12,
        "succeeded": successes,
        "failovers_triggered": after_telem["failover_count"] - before_failovers,
        "workers_used_during_outage": workers_used,
    }
    print(f"[Failover Result] {res}")
    return res


def run_security_privacy_checks() -> dict:
    u1 = f"userA_{uuid.uuid4().hex[:6]}"
    u2 = f"userB_{uuid.uuid4().hex[:6]}"
    t1 = register_or_login(u1, "passA123", consent=False)
    t2 = register_or_login(u2, "passB123", consent=True)

    with httpx.Client(timeout=5.0, trust_env=False) as client:
        unauth_r = client.post(f"{GATEWAY_URL}/api/predict", json={"text": "test", "strategy": "ucb1"})
        no_consent_r = client.post(
            f"{GATEWAY_URL}/api/predict",
            json={"text": "test", "strategy": "ucb1"},
            headers={"Authorization": f"Bearer {t1}"},
        )
        ok_r = client.post(
            f"{GATEWAY_URL}/api/predict",
            json={"text": "patient heart rate normal", "strategy": "ucb1"},
            headers={"Authorization": f"Bearer {t2}"},
        )
        job_id = ok_r.json()["job_id"]
        cross_r = client.get(
            f"{GATEWAY_URL}/api/jobs/{job_id}",
            headers={"Authorization": f"Bearer {t1}"},
        )

    res = {
        "unauthenticated_status": unauth_r.status_code,
        "no_consent_status": no_consent_r.status_code,
        "authorized_status": ok_r.status_code,
        "cross_user_access_status": cross_r.status_code,
    }
    print(f"[Security & Consent] {res}")
    assert res == {
        "unauthenticated_status": 401,
        "no_consent_status": 403,
        "authorized_status": 200,
        "cross_user_access_status": 403,
    }
    return res


def plot_results(sched: dict, conc: dict) -> None:
    strategies = list(sched.keys())
    avgs = [sched[s]["avg_latency_ms"] for s in strategies]
    p95s = [sched[s]["p95_latency_ms"] for s in strategies]
    tputs = [sched[s]["throughput_rps"] for s in strategies]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.2), dpi=150)
    x = np.arange(len(strategies))
    w = 0.35
    ax1.bar(x - w / 2, avgs, w, label="Avg Latency (ms)", color="#195B43")
    ax1.bar(x + w / 2, p95s, w, label="P95 Latency (ms)", color="#f59e0b")
    ax1.set_xticks(x)
    ax1.set_xticklabels(["Round Robin", "Least Conn", "AI UCB1 Bandit"])
    ax1.set_ylabel("Latency (ms)")
    ax1.set_title("Scheduling Latency Under Heterogeneous Workers", fontweight="bold")
    ax1.legend()
    ax1.grid(True, axis="y", alpha=0.3)

    ax2.bar(["Round Robin", "Least Conn", "AI UCB1 Bandit"], tputs, color="#2563eb")
    ax2.set_ylabel("Throughput (req/s)")
    ax2.set_title("Scheduling Throughput Comparison", fontweight="bold")
    ax2.grid(True, axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "scheduling_comparison.png", dpi=150)
    plt.close(fig)

    levels = [conc[k]["concurrency"] for k in conc]
    c_tputs = [conc[k]["throughput_rps"] for k in conc]
    c_lats = [conc[k]["avg_latency_ms"] for k in conc]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.0), dpi=150)
    ax1.plot(levels, c_tputs, marker="o", lw=2, color="#195B43")
    ax1.set_xlabel("Concurrent Clients")
    ax1.set_ylabel("Throughput (req/s)")
    ax1.set_title("NeuroRoute Throughput Scaling (UCB1)", fontweight="bold")
    ax1.grid(True, alpha=0.3)

    ax2.plot(levels, c_lats, marker="s", lw=2, color="#dc2626")
    ax2.set_xlabel("Concurrent Clients")
    ax2.set_ylabel("Avg Latency (ms)")
    ax2.set_title("Average Latency vs. Concurrency", fontweight="bold")
    ax2.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "concurrency_scaling.png", dpi=150)
    plt.close(fig)


def main() -> None:
    wait_for_gateway()
    token = register_or_login("bench_user", "benchpass123", consent=True)
    sched = run_scheduling_benchmark(token)
    conc = run_concurrency_benchmark(token)
    failover = run_failover_experiment(token)
    sec = run_security_privacy_checks()
    plot_results(sched, conc)

    summary = {
        "scheduling": sched,
        "concurrency": conc,
        "failover": failover,
        "security_and_consent": sec,
    }
    out_json = EVIDENCE_DIR / "benchmark_results.json"
    out_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Saved benchmark results to {out_json}")


if __name__ == "__main__":
    main()
