"""Tests for Round-Robin, Least-Connections, UCB1 Bandit, and Circuit-Breaker Failover."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import time

import pytest

from src.router.scheduler import NoHealthyWorkersError, SmartRouter


def _start_mock_worker(worker_id: str, delay_ms: float, fail: bool = False):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):
            return

        def _send_json(self, code: int, payload: dict) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            if self.path == "/health":
                if fail:
                    self._send_json(500, {"error": "down"})
                    return
                self._send_json(200, {"worker_id": worker_id, "status": "healthy", "lamport_ts": 1})

        def do_POST(self):
            if self.path == "/infer":
                if fail:
                    self._send_json(500, {"error": "down"})
                    return
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                if delay_ms > 0:
                    time.sleep(delay_ms / 1000.0)
                self._send_json(
                    200,
                    {
                        "job_id": body["job_id"],
                        "worker_id": worker_id,
                        "predicted_label": "infrastructure_alert",
                        "confidence": 0.88,
                        "inference_ms": delay_ms,
                        "lamport_ts": (body.get("lamport_ts") or 0) + 1,
                    },
                )

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_port}"


def test_ucb1_prefers_faster_heterogeneous_worker() -> None:
    s_fast, url_fast = _start_mock_worker("worker-fast", delay_ms=5)
    s_slow, url_slow = _start_mock_worker("worker-slow", delay_ms=120)
    try:
        router = SmartRouter([("worker-fast", url_fast), ("worker-slow", url_slow)])
        counts = {"worker-fast": 0, "worker-slow": 0}
        for idx in range(20):
            res = router.route_inference(f"job-{idx}", "server cpu spike", strategy="ucb1")
            counts[res["worker_id"]] += 1

        # UCB1 should explore both, then strongly favor the fast worker
        assert counts["worker-fast"] > counts["worker-slow"]
        status = router.get_status()
        assert status["lamport_ts"] >= 20
    finally:
        s_fast.shutdown()
        s_fast.server_close()
        s_slow.shutdown()
        s_slow.server_close()


def test_automatic_failover_when_worker_crashes() -> None:
    s_dead, url_dead = _start_mock_worker("worker-dead", delay_ms=5, fail=True)
    s_alive, url_alive = _start_mock_worker("worker-alive", delay_ms=5, fail=False)
    try:
        router = SmartRouter([("worker-dead", url_dead), ("worker-alive", url_alive)])
        res = router.route_inference("job-failover", "worker heartbeat missed", strategy="round_robin")
        assert res["worker_id"] == "worker-alive"
        assert res["attempts"] == 2
        assert router.get_status()["failover_count"] == 1
    finally:
        s_dead.shutdown()
        s_dead.server_close()
        s_alive.shutdown()
        s_alive.server_close()


def test_all_workers_down_raises_no_healthy_workers() -> None:
    s1, url1 = _start_mock_worker("w1", delay_ms=0, fail=True)
    try:
        router = SmartRouter([("w1", url1)])
        with pytest.raises(NoHealthyWorkersError):
            router.route_inference("job-none", "test", strategy="round_robin")
    finally:
        s1.shutdown()
        s1.server_close()
