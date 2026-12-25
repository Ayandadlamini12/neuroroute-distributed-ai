"""Adaptive Layer-7 AI Router with Round-Robin, Least-Connections, UCB1 Bandit & Failover."""

from __future__ import annotations

import json
import math
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any

import httpx

from src.common.lamport import LamportClock

VALID_STRATEGIES = ("round_robin", "least_connections", "ucb1")


@dataclass
class WorkerState:
    worker_id: str
    url: str
    healthy: bool = True
    active_connections: int = 0
    ewma_latency_ms: float = 25.0
    total_requests: int = 0
    total_failures: int = 0
    consecutive_failures: int = 0
    circuit_open_until: float = 0.0
    ucb_pulls: int = 0
    ucb_reward_sum: float = 0.0
    last_heartbeat_ts: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        avg_reward = self.ucb_reward_sum / self.ucb_pulls if self.ucb_pulls > 0 else 0.0
        return {
            "worker_id": self.worker_id,
            "url": self.url,
            "healthy": self.healthy,
            "active_connections": self.active_connections,
            "ewma_latency_ms": round(self.ewma_latency_ms, 2),
            "total_requests": self.total_requests,
            "total_failures": self.total_failures,
            "ucb_pulls": self.ucb_pulls,
            "avg_reward": round(avg_reward, 2),
            "circuit_open": time.time() < self.circuit_open_until,
        }


class NoHealthyWorkersError(Exception):
    """Raised when all registered workers fail or are circuit-broken."""


class SmartRouter:
    """Thread-safe intelligent Layer-7 router with circuit breaking and automatic failover."""

    def __init__(
        self,
        worker_urls: list[tuple[str, str]],
        clock: LamportClock | None = None,
        redis_url: str = "",
        ewma_alpha: float = 0.35,
        ucb_c: float = 12.0,
        circuit_cooldown_sec: float = 8.0,
        request_timeout_sec: float = 4.0,
    ) -> None:
        self._lock = threading.Lock()
        self._workers: list[WorkerState] = [
            WorkerState(worker_id=wid, url=url.rstrip("/")) for wid, url in worker_urls
        ]
        self._rr_index = 0
        self._total_ucb_pulls = 0
        self._clock = clock or LamportClock()
        self._ewma_alpha = ewma_alpha
        self._ucb_c = ucb_c
        self._circuit_cooldown_sec = circuit_cooldown_sec
        self._request_timeout_sec = request_timeout_sec
        self._events: deque[dict[str, Any]] = deque(maxlen=100)
        self._failover_count = 0
        self._redis = None
        if redis_url:
            try:
                import redis

                self._redis = redis.Redis.from_url(
                    redis_url, decode_responses=True, socket_timeout=1.5
                )
            except Exception:
                self._redis = None

    def _log_event(self, event_type: str, detail: dict[str, Any]) -> None:
        ts = self._clock.tick()
        entry = {
            "lamport_ts": ts,
            "event_type": event_type,
            "wall_time": round(time.time(), 3),
            **detail,
        }
        self._events.appendleft(entry)
        if self._redis is not None:
            try:
                self._redis.lpush("neuroroute:events", json.dumps(entry))
                self._redis.ltrim("neuroroute:events", 0, 99)
            except Exception:
                pass

    def _available_workers_locked(self, excluded: set[str]) -> list[WorkerState]:
        now = time.time()
        avail: list[WorkerState] = []
        for w in self._workers:
            if w.worker_id in excluded:
                continue
            if not w.healthy and now >= w.circuit_open_until:
                # Half-open probe allowed after cooldown
                w.healthy = True
            if w.healthy:
                avail.append(w)
        return avail

    def _select_worker_locked(self, strategy: str, excluded: set[str]) -> WorkerState:
        candidates = self._available_workers_locked(excluded)
        if not candidates:
            raise NoHealthyWorkersError("No healthy AI workers are currently available.")

        if strategy == "round_robin":
            chosen = candidates[self._rr_index % len(candidates)]
            self._rr_index += 1
            return chosen

        if strategy == "least_connections":
            return min(
                candidates,
                key=lambda w: (w.active_connections, w.ewma_latency_ms),
            )

        # Default: UCB1 Contextual Bandit + active-connection load penalty
        for w in candidates:
            if w.ucb_pulls == 0:
                return w

        total = max(1, self._total_ucb_pulls)

        def ucb_score(w: WorkerState) -> float:
            mean_reward = w.ucb_reward_sum / w.ucb_pulls
            explore = self._ucb_c * math.sqrt(math.log(total) / w.ucb_pulls)
            load_penalty = 8.0 * w.active_connections
            return mean_reward + explore - load_penalty

        return max(candidates, key=ucb_score)

    def route_inference(
        self,
        job_id: str,
        text: str,
        strategy: str = "ucb1",
    ) -> dict[str, Any]:
        if strategy not in VALID_STRATEGIES:
            raise ValueError(f"Unsupported strategy '{strategy}'. Choose from {VALID_STRATEGIES}.")

        excluded: set[str] = set()
        attempts = 0
        max_attempts = max(1, len(self._workers))
        last_error: str = "unknown error"

        while attempts < max_attempts:
            attempts += 1
            with self._lock:
                worker = self._select_worker_locked(strategy, excluded)
                worker.active_connections += 1
                send_ts = self._clock.send_event()

            t0 = time.perf_counter()
            try:
                with httpx.Client(timeout=self._request_timeout_sec, trust_env=False) as client:
                    resp = client.post(
                        f"{worker.url}/infer",
                        json={"job_id": job_id, "text": text, "lamport_ts": send_ts},
                    )
                    resp.raise_for_status()
                    data = resp.json()
                latency_ms = (time.perf_counter() - t0) * 1000.0
                remote_ts = data.get("lamport_ts")
                merged_ts = self._clock.receive_event(remote_ts)

                with self._lock:
                    worker.active_connections = max(0, worker.active_connections - 1)
                    worker.total_requests += 1
                    worker.consecutive_failures = 0
                    worker.healthy = True
                    worker.ewma_latency_ms = (
                        self._ewma_alpha * latency_ms
                        + (1.0 - self._ewma_alpha) * worker.ewma_latency_ms
                    )
                    reward = 1000.0 / (latency_ms + 5.0)
                    worker.ucb_pulls += 1
                    worker.ucb_reward_sum += reward
                    self._total_ucb_pulls += 1

                self._log_event(
                    "ROUTED_SUCCESS",
                    {
                        "job_id": job_id,
                        "strategy": strategy,
                        "worker_id": worker.worker_id,
                        "latency_ms": round(latency_ms, 2),
                        "attempts": attempts,
                    },
                )
                return {
                    "job_id": job_id,
                    "strategy": strategy,
                    "worker_id": worker.worker_id,
                    "predicted_label": data["predicted_label"],
                    "confidence": data["confidence"],
                    "latency_ms": round(latency_ms, 2),
                    "lamport_ts": merged_ts,
                    "attempts": attempts,
                }
            except Exception as exc:
                last_error = str(exc)
                with self._lock:
                    worker.active_connections = max(0, worker.active_connections - 1)
                    worker.total_failures += 1
                    worker.consecutive_failures += 1
                    worker.healthy = False
                    worker.circuit_open_until = time.time() + self._circuit_cooldown_sec
                    excluded.add(worker.worker_id)
                    self._failover_count += 1
                self._log_event(
                    "WORKER_FAILOVER",
                    {
                        "job_id": job_id,
                        "failed_worker": worker.worker_id,
                        "reason": last_error[:120],
                    },
                )

        raise NoHealthyWorkersError(
            f"All workers failed after {attempts} attempt(s). Last error: {last_error}"
        )

    def probe_health(self) -> list[dict[str, Any]]:
        """Actively poll /health on all registered workers and update state."""
        with self._lock:
            workers_snapshot = list(self._workers)

        for w in workers_snapshot:
            try:
                with httpx.Client(timeout=1.5, trust_env=False) as client:
                    resp = client.get(f"{w.url}/health")
                    resp.raise_for_status()
                    data = resp.json()
                self._clock.receive_event(data.get("lamport_ts"))
                with self._lock:
                    w.healthy = True
                    w.consecutive_failures = 0
                    w.last_heartbeat_ts = time.time()
            except Exception:
                with self._lock:
                    w.healthy = False
                    w.consecutive_failures += 1

        return self.get_status()["workers"]

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            workers = [w.to_dict() for w in self._workers]
            events = list(self._events)[:20]
            failovers = self._failover_count
        return {
            "lamport_ts": self._clock.now(),
            "failover_count": failovers,
            "workers": workers,
            "recent_events": events,
        }
