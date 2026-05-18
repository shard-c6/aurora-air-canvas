from __future__ import annotations

from typing import Tuple

import cv2
import numpy as np


def preprocess_letter(image_bgr: np.ndarray, target_size: Tuple[int, int] = (28, 28)) -> np.ndarray:
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    _, binary = cv2.threshold(gray, 12, 255, cv2.THRESH_BINARY)

    coords = cv2.findNonZero(binary)
    if coords is None:
        return np.zeros((*target_size, 1), dtype=np.float32)

    x, y, w, h = cv2.boundingRect(coords)
    glyph = binary[y : y + h, x : x + w]
    side = max(w, h) + 18
    square = np.zeros((side, side), dtype=np.uint8)
    y_offset = (side - h) // 2
    x_offset = (side - w) // 2
    square[y_offset : y_offset + h, x_offset : x_offset + w] = glyph
    resized = cv2.resize(square, target_size, interpolation=cv2.INTER_AREA)
    normalized = resized.astype(np.float32) / 255.0
    return normalized[..., None]
