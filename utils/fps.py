from __future__ import annotations

import time
from collections import deque


class FPSCounter:
    def __init__(self, history: int = 24) -> None:
        self._last = time.perf_counter()
        self._samples: deque[float] = deque(maxlen=history)

    def tick(self) -> float:
        now = time.perf_counter()
        delta = max(now - self._last, 1e-6)
        self._last = now
        self._samples.append(1.0 / delta)
        return sum(self._samples) / len(self._samples)
