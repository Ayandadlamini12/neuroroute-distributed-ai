"""CPU-friendly scikit-learn AI inference engine for distributed worker nodes."""

from __future__ import annotations

import threading
import time
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

# Curated multi-domain training corpus for deterministic, fast startup (<0.1s)
_TRAINING_SAMPLES: list[tuple[str, str]] = [
    ("server cpu spike high latency timeout detected on node", "infrastructure_alert"),
    ("database connection pool exhausted retry failed", "infrastructure_alert"),
    ("disk usage exceeded 90 percent on storage volume", "infrastructure_alert"),
    ("worker heartbeat missed circuit breaker opened", "infrastructure_alert"),
    ("container out of memory killed by kernel", "infrastructure_alert"),
    ("unauthorized login attempt blocked invalid bearer token", "security_event"),
    ("brute force ssh scan detected from external ip", "security_event"),
    ("user revoked personal data consent policy enforced", "security_event"),
    ("sql injection payload blocked at api gateway", "security_event"),
    ("tls certificate validation failed on upstream host", "security_event"),
    ("quarterly revenue growth exceeded forecast by 12 percent", "business_analytics"),
    ("customer churn prediction model updated with new cohort", "business_analytics"),
    ("monthly subscription renewals increased across enterprise tier", "business_analytics"),
    ("inventory restock demand forecast for next quarter", "business_analytics"),
    ("conversion rate improved after checkout optimization", "business_analytics"),
    ("patient heart rate variability normal resting baseline", "health_telemetry"),
    ("sleep duration 7.5 hours deep sleep stage optimal", "health_telemetry"),
    ("elevated blood glucose reading after evening meal", "health_telemetry"),
    ("daily step count reached 10500 active minutes", "health_telemetry"),
    ("blood pressure systolic reading slightly above target", "health_telemetry"),
]


class TextClassificationEngine:
    """Lightweight TF-IDF + LogisticRegression classifier executed on worker nodes."""

    def __init__(self) -> None:
        texts = [t for t, _ in _TRAINING_SAMPLES]
        labels = [lbl for _, lbl in _TRAINING_SAMPLES]
        self._pipeline: Pipeline = Pipeline(
            [
                ("tfidf", TfidfVectorizer(ngram_range=(1, 2), lowercase=True)),
                ("clf", LogisticRegression(max_iter=500, random_state=42)),
            ]
        )
        self._pipeline.fit(texts, labels)
        self._classes = list(self._pipeline.classes_)
        self._lock = threading.Lock()

    def predict(self, text: str, simulated_delay_ms: float = 0.0) -> dict[str, Any]:
        """Run AI inference with optional simulated heterogeneous node delay."""
        t0 = time.perf_counter()
        if simulated_delay_ms > 0:
            time.sleep(simulated_delay_ms / 1000.0)
        with self._lock:
            probs = self._pipeline.predict_proba([text])[0]
        best_idx = int(probs.argmax())
        label = str(self._classes[best_idx])
        confidence = float(probs[best_idx])
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "predicted_label": label,
            "confidence": round(confidence, 4),
            "inference_ms": round(elapsed_ms, 2),
        }
