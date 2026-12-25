"""Tests for authentication, password hashing, consent enforcement, and privacy isolation."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.common.security import (
    AuthConsentError,
    AuthConsentStore,
    create_token,
    hash_password,
    verify_password,
    verify_token,
)


def test_password_hashing_and_token_verification() -> None:
    hashed = hash_password("StrongPass123")
    assert verify_password("StrongPass123", hashed) is True
    assert verify_password("WrongPass", hashed) is False

    token = create_token("ayanda", "secret-key")
    assert verify_token(token, "secret-key") == "ayanda"
    assert verify_token(token, "wrong-secret") is None
    assert verify_token(token + "tamper", "secret-key") is None


def test_registration_consent_purge_and_cross_user_isolation(tmp_path: Path) -> None:
    store = AuthConsentStore(tmp_path / "auth.db")
    try:
        alice = store.register_user("alice", "secret123", consent_granted=False)
        assert alice["consent_granted"] is False
        assert store.has_consent("alice") is False

        with pytest.raises(AuthConsentError) as dup_exc:
            store.register_user("alice", "secret123", consent_granted=True)
        assert dup_exc.value.status_code == 409

        store.register_user("bob", "secret456", consent_granted=True)
        assert store.has_consent("bob") is True

        rec = store.record_job(
            job_id="job-001",
            owner="bob",
            strategy="ucb1",
            worker_id="worker-1",
            predicted_label="security_event",
            confidence=0.91,
            latency_ms=14.2,
            lamport_ts=5,
            raw_text="sensitive personal log",
        )
        # Raw text is never stored; only SHA-256 digest
        assert "sensitive personal log" not in str(rec)
        assert len(rec["payload_sha256"]) == 64

        # Cross-user access must be rejected with 403
        with pytest.raises(AuthConsentError) as forbidden_exc:
            store.get_job("job-001", requester="alice")
        assert forbidden_exc.value.status_code == 403

        # Owner can read own job
        assert store.get_job("job-001", requester="bob")["job_id"] == "job-001"

        # Revoking consent purges personal job history
        store.set_consent("bob", False)
        assert store.has_consent("bob") is False
        assert store.list_user_jobs("bob") == []
    finally:
        store.close()
