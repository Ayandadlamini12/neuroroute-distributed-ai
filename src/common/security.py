"""Authentication, PBKDF2 password hashing, HMAC tokens, consent & privacy store."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def hash_password(password: str, salt: bytes | None = None) -> str:
    """Hash a password with PBKDF2-HMAC-SHA256 and a random 16-byte salt."""
    if not isinstance(password, str) or len(password) < 6:
        raise ValueError("Password must be at least 6 characters long.")
    salt_bytes = salt if salt is not None else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_bytes, 120_000)
    return f"{salt_bytes.hex()}:{digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2 salt:digest string."""
    try:
        salt_hex, digest_hex = stored_hash.split(":", 1)
        salt_bytes = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except ValueError:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_bytes, 120_000)
    return hmac.compare_digest(actual, expected)


def create_token(username: str, secret_key: str, ttl_seconds: int = 86_400) -> str:
    """Issue a signed HMAC-SHA256 bearer token."""
    payload = {"sub": username, "exp": int(time.time()) + ttl_seconds}
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(secret_key.encode("utf-8"), b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def verify_token(token: str, secret_key: str) -> str | None:
    """Validate token signature and expiration; return username or None."""
    try:
        b64, sig = token.split(".", 1)
    except ValueError:
        return None
    expected_sig = hmac.new(
        secret_key.encode("utf-8"), b64.encode("ascii"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        return None
    padded = b64 + "=" * (-len(b64) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
    except Exception:
        return None
    if int(payload.get("exp", 0)) < int(time.time()):
        return None
    sub = payload.get("sub")
    return str(sub) if isinstance(sub, str) and sub else None


class AuthConsentError(Exception):
    """Domain error for authentication, consent, and privacy enforcement."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class AuthConsentStore:
    """Thread-safe SQLite store for users, consent records, and isolated job history."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(
            str(self.db_path), check_same_thread=False, timeout=10.0
        )
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute("PRAGMA foreign_keys = ON;")
            self._conn.execute("PRAGMA journal_mode = WAL;")
            self._init_schema()

    def _init_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                username TEXT PRIMARY KEY,
                password_hash TEXT NOT NULL,
                consent_granted INTEGER NOT NULL DEFAULT 0,
                consent_updated_at TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS job_records (
                job_id TEXT PRIMARY KEY,
                owner TEXT NOT NULL REFERENCES users(username) ON DELETE CASCADE,
                strategy TEXT NOT NULL,
                worker_id TEXT NOT NULL,
                predicted_label TEXT NOT NULL,
                confidence REAL NOT NULL,
                latency_ms REAL NOT NULL,
                lamport_ts INTEGER NOT NULL,
                payload_sha256 TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS consent_audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL REFERENCES users(username) ON DELETE CASCADE,
                action TEXT NOT NULL,
                timestamp TEXT NOT NULL
            );
            """
        )
        self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def register_user(self, username: str, password: str, consent_granted: bool) -> dict[str, Any]:
        cleaned = username.strip() if isinstance(username, str) else ""
        if not cleaned or any(ch.isspace() for ch in cleaned):
            raise AuthConsentError(400, "Username must be a non-empty string without spaces.")
        try:
            pw_hash = hash_password(password)
        except ValueError as exc:
            raise AuthConsentError(400, str(exc)) from exc

        now = _utc_now()
        consent_int = 1 if consent_granted else 0
        with self._lock:
            if self._conn.execute(
                "SELECT 1 FROM users WHERE username = ?", (cleaned,)
            ).fetchone():
                raise AuthConsentError(409, f"Username '{cleaned}' is already registered.")
            self._conn.execute(
                """
                INSERT INTO users (username, password_hash, consent_granted, consent_updated_at, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (cleaned, pw_hash, consent_int, now if consent_granted else None, now),
            )
            self._conn.execute(
                "INSERT INTO consent_audit (username, action, timestamp) VALUES (?, ?, ?)",
                (cleaned, "GRANTED_AT_REGISTER" if consent_granted else "DECLINED_AT_REGISTER", now),
            )
            self._conn.commit()
        return {
            "username": cleaned,
            "consent_granted": bool(consent_granted),
            "created_at": now,
        }

    def authenticate(self, username: str, password: str) -> dict[str, Any]:
        cleaned = username.strip() if isinstance(username, str) else ""
        with self._lock:
            row = self._conn.execute(
                "SELECT username, password_hash, consent_granted FROM users WHERE username = ?",
                (cleaned,),
            ).fetchone()
        if row is None or not verify_password(password, row["password_hash"]):
            raise AuthConsentError(401, "Invalid username or password.")
        return {
            "username": row["username"],
            "consent_granted": bool(row["consent_granted"]),
        }

    def set_consent(self, username: str, granted: bool) -> dict[str, Any]:
        now = _utc_now()
        with self._lock:
            row = self._conn.execute(
                "SELECT 1 FROM users WHERE username = ?", (username,)
            ).fetchone()
            if row is None:
                raise AuthConsentError(404, "User not found.")
            self._conn.execute(
                "UPDATE users SET consent_granted = ?, consent_updated_at = ? WHERE username = ?",
                (1 if granted else 0, now, username),
            )
            self._conn.execute(
                "INSERT INTO consent_audit (username, action, timestamp) VALUES (?, ?, ?)",
                (username, "GRANTED" if granted else "REVOKED", now),
            )
            if not granted:
                # Data minimization: purge stored user job history when consent is revoked
                self._conn.execute("DELETE FROM job_records WHERE owner = ?", (username,))
            self._conn.commit()
        return {"username": username, "consent_granted": granted, "updated_at": now}

    def has_consent(self, username: str) -> bool:
        with self._lock:
            row = self._conn.execute(
                "SELECT consent_granted FROM users WHERE username = ?", (username,)
            ).fetchone()
        return bool(row and row["consent_granted"] == 1)

    def record_job(
        self,
        job_id: str,
        owner: str,
        strategy: str,
        worker_id: str,
        predicted_label: str,
        confidence: float,
        latency_ms: float,
        lamport_ts: int,
        raw_text: str,
    ) -> dict[str, Any]:
        # Privacy protection: store SHA-256 digest of text instead of raw personal payload
        payload_hash = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()
        now = _utc_now()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO job_records (
                    job_id, owner, strategy, worker_id, predicted_label,
                    confidence, latency_ms, lamport_ts, payload_sha256, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job_id,
                    owner,
                    strategy,
                    worker_id,
                    predicted_label,
                    float(confidence),
                    float(latency_ms),
                    int(lamport_ts),
                    payload_hash,
                    now,
                ),
            )
            self._conn.commit()
        return {
            "job_id": job_id,
            "owner": owner,
            "strategy": strategy,
            "worker_id": worker_id,
            "predicted_label": predicted_label,
            "confidence": round(float(confidence), 4),
            "latency_ms": round(float(latency_ms), 2),
            "lamport_ts": int(lamport_ts),
            "payload_sha256": payload_hash,
            "created_at": now,
        }

    def list_user_jobs(self, username: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT job_id, owner, strategy, worker_id, predicted_label,
                       confidence, latency_ms, lamport_ts, payload_sha256, created_at
                FROM job_records
                WHERE owner = ?
                ORDER BY created_at DESC
                LIMIT 50
                """,
                (username,),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_job(self, job_id: str, requester: str) -> dict[str, Any]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM job_records WHERE job_id = ?", (job_id,)
            ).fetchone()
        if row is None:
            raise AuthConsentError(404, f"Job '{job_id}' not found.")
        if row["owner"] != requester:
            raise AuthConsentError(403, "Forbidden: you cannot access another user's job.")
        return dict(row)
