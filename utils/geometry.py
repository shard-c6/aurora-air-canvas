from __future__ import annotations

from typing import Tuple

import numpy as np


Point = Tuple[int, int]


def distance(a: Point, b: Point) -> float:
    return float(np.linalg.norm(np.array(a, dtype=np.float32) - np.array(b, dtype=np.float32)))


def midpoint(a: Point, b: Point) -> Point:
    return int((a[0] + b[0]) * 0.5), int((a[1] + b[1]) * 0.5)


def clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


def lerp_point(a: Point, b: Point, t: float) -> Point:
    return int(a[0] + (b[0] - a[0]) * t), int(a[1] + (b[1] - a[1]) * t)
