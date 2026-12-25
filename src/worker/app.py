"""Distributed AI Worker Node service."""

from __future__ import annotations

import json
import os
import threading
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from pydantic import BaseModel

from src.common.ai_engine import TextClassificationEngine
from src.common.lamport import LamportClock

WORKER_ID = os.getenv("WORKER_ID", "worker-1")
BASE_DELAY_MS = float(os.getenv("BASE_DELAY_MS", "0"))
REDIS_URL = os.getenv("REDIS_URL", "")
HEARTBEAT_INTERVAL = float(os.getenv("HEARTBEAT_INTERVAL_SEC", "2.0"))

engine = TextClassificationEngine()
clock = LamportClock()
_active_lock = threading.Lock()
_active_requests = 0
_stop_event = threading.Event()


class InferRequest(BaseModel):
    job_id: str
    text: str
    lamport_ts: int | None = None


def _heartbeat_loop() -> None:
    if not REDIS_URL:
        return
    try:
        import redis

        client = redis.Redis.from_url(REDIS_URL, decode_responses=True, socket_timeout=2.0)
    except Exception:
        return

    while not _stop_event.is_set():
        try:
            ts = clock.tick()
            with _active_lock:
                active = _active_requests
            payload = {
                "worker_id": WORKER_ID,
                "status": "healthy",
                "active_requests": active,
                "base_delay_ms": BASE_DELAY_MS,
                "lamport_ts": ts,
                "updated_at": time.time(),
            }
            client.setex(f"neuroroute:heartbeat:{WORKER_ID}", 8, json.dumps(payload))
        except Exception:
            pass
        _stop_event.wait(HEARTBEAT_INTERVAL)


@asynccontextmanager
async def lifespan(_: FastAPI):
    _stop_event.clear()
    thread = threading.Thread(target=_heartbeat_loop, daemon=True, name=f"hb-{WORKER_ID}")
    thread.start()
    yield
    _stop_event.set()
    thread.join(timeout=2.0)


app = FastAPI(title=f"NeuroRoute Worker ({WORKER_ID})", lifespan=lifespan)


@app.get("/health")
def health() -> dict[str, object]:
    with _active_lock:
        active = _active_requests
    return {
        "worker_id": WORKER_ID,
        "status": "healthy",
        "active_requests": active,
        "base_delay_ms": BASE_DELAY_MS,
        "lamport_ts": clock.tick(),
    }


@app.post("/infer")
def infer(req: InferRequest) -> dict[str, object]:
    global _active_requests
    clock.receive_event(req.lamport_ts)
    with _active_lock:
        _active_requests += 1
    try:
        result = engine.predict(req.text, simulated_delay_ms=BASE_DELAY_MS)
        reply_ts = clock.send_event()
        return {
            "job_id": req.job_id,
            "worker_id": WORKER_ID,
            "predicted_label": result["predicted_label"],
            "confidence": result["confidence"],
            "inference_ms": result["inference_ms"],
            "lamport_ts": reply_ts,
        }
    finally:
        with _active_lock:
            _active_requests -= 1
