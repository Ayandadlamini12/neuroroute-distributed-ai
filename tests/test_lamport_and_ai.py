"""Tests for Lamport logical clock and CPU AI text classification engine."""

from __future__ import annotations

from src.common.ai_engine import TextClassificationEngine
from src.common.lamport import LamportClock


def test_lamport_clock_causal_ordering() -> None:
    node_a = LamportClock()
    node_b = LamportClock()

    t1 = node_a.tick()
    assert t1 == 1
    send_ts = node_a.send_event()
    assert send_ts == 2

    # Node B receives a higher remote timestamp -> max(0, 2) + 1 = 3
    recv_ts = node_b.receive_event(send_ts)
    assert recv_ts == 3
    assert node_b.tick() == 4


def test_ai_engine_classifies_all_domains() -> None:
    engine = TextClassificationEngine()

    r1 = engine.predict("server cpu spike high latency timeout detected")
    r2 = engine.predict("unauthorized login attempt blocked invalid token")
    r3 = engine.predict("quarterly revenue growth exceeded forecast")
    r4 = engine.predict("patient heart rate variability normal sleep duration")

    assert r1["predicted_label"] == "infrastructure_alert"
    assert r2["predicted_label"] == "security_event"
    assert r3["predicted_label"] == "business_analytics"
    assert r4["predicted_label"] == "health_telemetry"
    assert 0.0 < r1["confidence"] <= 1.0
