"""Thread-safe Lamport logical clock for ordering distributed events."""

from __future__ import annotations

import threading


class LamportClock:
    """Maintains a monotonically increasing Lamport logical timestamp."""

    def __init__(self, initial: int = 0) -> None:
        self._time = initial
        self._lock = threading.Lock()

    def now(self) -> int:
        with self._lock:
            return self._time

    def tick(self) -> int:
        """Advance clock for a local internal event."""
        with self._lock:
            self._time += 1
            return self._time

    def send_event(self) -> int:
        """Advance clock before sending a message and return timestamp to attach."""
        return self.tick()

    def receive_event(self, remote_timestamp: int | None) -> int:
        """Update clock upon receiving a message: max(local, remote) + 1."""
        with self._lock:
            remote = int(remote_timestamp) if remote_timestamp is not None else 0
            self._time = max(self._time, remote) + 1
            return self._time
