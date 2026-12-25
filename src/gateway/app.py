"""NeuroRoute Auth/Consent Gateway, API, and Live Dashboard."""

from __future__ import annotations

import os
import threading
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from src.common.lamport import LamportClock
from src.common.security import (
    AuthConsentError,
    AuthConsentStore,
    create_token,
    verify_token,
)
from src.router.scheduler import NoHealthyWorkersError, SmartRouter, VALID_STRATEGIES

STATIC_DIR = Path(__file__).resolve().parent / "static"


class RegisterBody(BaseModel):
    username: str
    password: str
    consent_granted: bool = False


class LoginBody(BaseModel):
    username: str
    password: str


class ConsentBody(BaseModel):
    granted: bool


class PredictBody(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    strategy: str = "ucb1"


def _parse_workers_env(raw: str) -> list[tuple[str, str]]:
    """Parse 'worker-1=http://worker-1:8001,worker-2=http://worker-2:8002'."""
    items: list[tuple[str, str]] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if "=" in part:
            wid, url = part.split("=", 1)
            items.append((wid.strip(), url.strip()))
        else:
            items.append((f"worker-{len(items) + 1}", part))
    return items


def create_gateway_app(
    worker_urls: list[tuple[str, str]] | None = None,
    db_path: str | Path | None = None,
    secret_key: str | None = None,
    redis_url: str | None = None,
    enable_health_poller: bool = True,
) -> FastAPI:
    workers = worker_urls if worker_urls is not None else _parse_workers_env(
        os.getenv(
            "WORKER_URLS",
            "worker-1=http://worker-1:8001,worker-2=http://worker-2:8002,worker-3=http://worker-3:8003",
        )
    )
    resolved_db = Path(db_path or os.getenv("DB_PATH", "data/neuroroute.db"))
    resolved_secret = secret_key or os.getenv("AUTH_SECRET", "neuroroute-dev-secret-key")
    resolved_redis = redis_url if redis_url is not None else os.getenv("REDIS_URL", "")

    clock = LamportClock()
    store = AuthConsentStore(resolved_db)
    router = SmartRouter(worker_urls=workers, clock=clock, redis_url=resolved_redis)
    stop_event = threading.Event()

    def _poll_loop() -> None:
        while not stop_event.is_set():
            try:
                router.probe_health()
            except Exception:
                pass
            stop_event.wait(3.0)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        thread = None
        if enable_health_poller:
            stop_event.clear()
            thread = threading.Thread(target=_poll_loop, daemon=True, name="health-poller")
            thread.start()
        yield
        stop_event.set()
        if thread is not None:
            thread.join(timeout=2.0)
        store.close()

    app = FastAPI(title="NeuroRoute Gateway", lifespan=lifespan)
    app.state.store = store
    app.state.router = router

    def get_current_user(authorization: str | None = Header(default=None)) -> str:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Missing or invalid Authorization header.")
        token = authorization.split(" ", 1)[1].strip()
        username = verify_token(token, resolved_secret)
        if not username:
            raise HTTPException(status_code=401, detail="Invalid or expired token.")
        return username

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/health")
    def health() -> dict[str, object]:
        return {"status": "ok", "lamport_ts": clock.now()}

    @app.post("/api/register")
    def register(body: RegisterBody) -> dict[str, object]:
        try:
            user = store.register_user(body.username, body.password, body.consent_granted)
        except AuthConsentError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
        token = create_token(user["username"], resolved_secret)
        return {"token": token, **user}

    @app.post("/api/login")
    def login(body: LoginBody) -> dict[str, object]:
        try:
            user = store.authenticate(body.username, body.password)
        except AuthConsentError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
        token = create_token(user["username"], resolved_secret)
        return {"token": token, **user}

    @app.post("/api/consent")
    def update_consent(
        body: ConsentBody, username: str = Depends(get_current_user)
    ) -> dict[str, object]:
        try:
            return store.set_consent(username, body.granted)
        except AuthConsentError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    @app.post("/api/predict")
    def predict(
        body: PredictBody, username: str = Depends(get_current_user)
    ) -> dict[str, object]:
        if not store.has_consent(username):
            raise HTTPException(
                status_code=403,
                detail="Consent required: please grant personal data processing consent before submitting jobs.",
            )
        if body.strategy not in VALID_STRATEGIES:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid strategy '{body.strategy}'. Valid options: {VALID_STRATEGIES}",
            )
        job_id = f"job-{uuid.uuid4().hex[:10]}"
        try:
            routed = router.route_inference(job_id=job_id, text=body.text, strategy=body.strategy)
        except NoHealthyWorkersError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

        record = store.record_job(
            job_id=job_id,
            owner=username,
            strategy=routed["strategy"],
            worker_id=routed["worker_id"],
            predicted_label=routed["predicted_label"],
            confidence=routed["confidence"],
            latency_ms=routed["latency_ms"],
            lamport_ts=routed["lamport_ts"],
            raw_text=body.text,
        )
        record["attempts"] = routed["attempts"]
        return record

    @app.get("/api/jobs")
    def list_jobs(username: str = Depends(get_current_user)) -> dict[str, object]:
        return {"owner": username, "jobs": store.list_user_jobs(username)}

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: str, username: str = Depends(get_current_user)) -> dict[str, object]:
        try:
            return store.get_job(job_id, username)
        except AuthConsentError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    @app.get("/api/telemetry")
    def telemetry() -> dict[str, object]:
        return router.get_status()

    @app.post("/api/telemetry/probe")
    def probe() -> dict[str, object]:
        return {"workers": router.probe_health()}

    return app


app = create_gateway_app()
