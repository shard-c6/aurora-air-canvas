from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple

import cv2
import numpy as np

from utils.geometry import lerp_point


Point = Tuple[int, int]
Color = Tuple[int, int, int]


@dataclass
class Stroke:
    points: List[Point]
    color: Color
    size: int
    eraser: bool = False


class DrawingCanvas:
    def __init__(self, width: int, height: int, stroke_smoothing: float = 0.35) -> None:
        self.width = width
        self.height = height
        self.stroke_smoothing = stroke_smoothing
        self.layer = np.zeros((height, width, 3), dtype=np.uint8)
        self.mask = np.zeros((height, width), dtype=np.uint8)
        self._current: Optional[Stroke] = None
        self._last_smoothed: Optional[Point] = None
        self._undo_stack: List[Stroke] = []
        self._redo_stack: List[Stroke] = []

    def resize(self, width: int, height: int) -> None:
        if width == self.width and height == self.height:
            return
        self.width = width
        self.height = height
        self.layer = cv2.resize(self.layer, (width, height), interpolation=cv2.INTER_LINEAR)
        self.mask = cv2.resize(self.mask, (width, height), interpolation=cv2.INTER_NEAREST)
        self._redraw()

    def begin_stroke(self, point: Point, color: Color, size: int, eraser: bool = False) -> None:
        if self._current is None or self._current.eraser != eraser:
            self.finish_stroke()
            self._current = Stroke(points=[point], color=color, size=size, eraser=eraser)
            self._last_smoothed = point

    def add_point(self, point: Point, color: Color, size: int, eraser: bool = False) -> None:
        if self._current is None:
            self.begin_stroke(point, color, size, eraser)
            return

        if self._current.eraser != eraser:
            self.begin_stroke(point, color, size, eraser)
            return

        previous = self._last_smoothed or point
        smoothed = lerp_point(previous, point, self.stroke_smoothing)
        self._current.points.append(smoothed)
        self._last_smoothed = smoothed
        self._draw_segment(previous, smoothed, color, size, eraser)

    def finish_stroke(self) -> None:
        if self._current and len(self._current.points) > 1:
            self._undo_stack.append(self._current)
            self._redo_stack.clear()
        self._current = None
        self._last_smoothed = None

    def clear(self) -> None:
        self.finish_stroke()
        self.layer[:] = 0
        self.mask[:] = 0
        self._undo_stack.clear()
        self._redo_stack.clear()

    def undo(self) -> None:
        self.finish_stroke()
        if not self._undo_stack:
            return
        self._redo_stack.append(self._undo_stack.pop())
        self._redraw()

    def redo(self) -> None:
        self.finish_stroke()
        if not self._redo_stack:
            return
        self._undo_stack.append(self._redo_stack.pop())
        self._redraw()

    def composite(self, frame: np.ndarray, alpha: float = 0.92) -> np.ndarray:
        colored = cv2.bitwise_and(self.layer, self.layer, mask=self.mask)
        mask_3c = cv2.cvtColor(self.mask, cv2.COLOR_GRAY2BGR)
        blended = cv2.addWeighted(frame, 1.0, colored, alpha, 0)
        return np.where(mask_3c > 0, blended, frame)

    def export(self, directory: Path) -> Path:
        directory.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output = directory / f"air_drawing_{stamp}.png"
        transparent = np.zeros((self.height, self.width, 4), dtype=np.uint8)
        transparent[:, :, :3] = self.layer
        transparent[:, :, 3] = self.mask
        cv2.imwrite(str(output), transparent)
        return output

    def drawing_bounds(self) -> Optional[Tuple[int, int, int, int]]:
        coords = cv2.findNonZero(self.mask)
        if coords is None:
            return None
        x, y, w, h = cv2.boundingRect(coords)
        return x, y, w, h

    def crop_for_recognition(self, padding: int = 36) -> Optional[np.ndarray]:
        bounds = self.drawing_bounds()
        if bounds is None:
            return None
        x, y, w, h = bounds
        x1 = max(0, x - padding)
        y1 = max(0, y - padding)
        x2 = min(self.width, x + w + padding)
        y2 = min(self.height, y + h + padding)
        return self.layer[y1:y2, x1:x2]

    def _draw_segment(self, a: Point, b: Point, color: Color, size: int, eraser: bool) -> None:
        line_color = (0, 0, 0) if eraser else color
        draw_size = max(3, size)

        if eraser:
            cv2.line(self.layer, a, b, line_color, draw_size, cv2.LINE_AA)
            cv2.line(self.mask, a, b, 0, draw_size, cv2.LINE_AA)
            return

        glow_size = max(draw_size + 12, int(draw_size * 2.8))
        glow = tuple(int(c * 0.45) for c in color)
        cv2.line(self.layer, a, b, glow, glow_size, cv2.LINE_AA)
        cv2.line(self.layer, a, b, color, draw_size, cv2.LINE_AA)
        cv2.line(self.mask, a, b, 255, glow_size, cv2.LINE_AA)

    def _redraw(self) -> None:
        self.layer[:] = 0
        self.mask[:] = 0
        for stroke in self._undo_stack:
            for prev, point in zip(stroke.points, stroke.points[1:]):
                self._draw_segment(prev, point, stroke.color, stroke.size, stroke.eraser)
