from __future__ import annotations

from typing import Tuple

import cv2
import numpy as np


Color = Tuple[int, int, int]


def alpha_blend(base: np.ndarray, overlay: np.ndarray, alpha: float) -> np.ndarray:
    return cv2.addWeighted(overlay, alpha, base, 1.0 - alpha, 0)


def rounded_rect(
    image: np.ndarray,
    top_left: Tuple[int, int],
    bottom_right: Tuple[int, int],
    color: Color,
    radius: int = 18,
    thickness: int = -1,
    line_type: int = cv2.LINE_AA,
) -> None:
    x1, y1 = top_left
    x2, y2 = bottom_right
    radius = min(radius, (x2 - x1) // 2, (y2 - y1) // 2)

    if thickness < 0:
        cv2.rectangle(image, (x1 + radius, y1), (x2 - radius, y2), color, thickness, line_type)
        cv2.rectangle(image, (x1, y1 + radius), (x2, y2 - radius), color, thickness, line_type)
        cv2.circle(image, (x1 + radius, y1 + radius), radius, color, thickness, line_type)
        cv2.circle(image, (x2 - radius, y1 + radius), radius, color, thickness, line_type)
        cv2.circle(image, (x1 + radius, y2 - radius), radius, color, thickness, line_type)
        cv2.circle(image, (x2 - radius, y2 - radius), radius, color, thickness, line_type)
        return

    cv2.line(image, (x1 + radius, y1), (x2 - radius, y1), color, thickness, line_type)
    cv2.line(image, (x1 + radius, y2), (x2 - radius, y2), color, thickness, line_type)
    cv2.line(image, (x1, y1 + radius), (x1, y2 - radius), color, thickness, line_type)
    cv2.line(image, (x2, y1 + radius), (x2, y2 - radius), color, thickness, line_type)
    cv2.ellipse(image, (x1 + radius, y1 + radius), (radius, radius), 180, 0, 90, color, thickness, line_type)
    cv2.ellipse(image, (x2 - radius, y1 + radius), (radius, radius), 270, 0, 90, color, thickness, line_type)
    cv2.ellipse(image, (x2 - radius, y2 - radius), (radius, radius), 0, 0, 90, color, thickness, line_type)
    cv2.ellipse(image, (x1 + radius, y2 - radius), (radius, radius), 90, 0, 90, color, thickness, line_type)


def glow_circle(
    image: np.ndarray,
    center: Tuple[int, int],
    color: Color,
    radius: int,
    intensity: float = 0.65,
) -> None:
    overlay = image.copy()
    for scale, alpha in ((3.2, 0.11), (2.1, 0.16), (1.2, 0.24)):
        cv2.circle(overlay, center, int(radius * scale), color, -1, cv2.LINE_AA)
        image[:] = alpha_blend(image, overlay, alpha * intensity)
    cv2.circle(image, center, radius, color, 2, cv2.LINE_AA)
