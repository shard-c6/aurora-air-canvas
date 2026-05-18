from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

import cv2
import numpy as np

from config import AppConfig
from gesture_engine import GestureMode, GestureState
from utils.render import alpha_blend, glow_circle, rounded_rect


Point = Tuple[int, int]
Color = Tuple[int, int, int]


@dataclass
class PaletteAction:
    name: str
    rect: Tuple[int, int, int, int]
    color: Color


class FuturisticHUD:
    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self._start = time.perf_counter()
        self._last_toast = ""
        self._toast_until = 0.0

    def notify(self, message: str, seconds: float = 1.8) -> None:
        self._last_toast = message
        self._toast_until = time.perf_counter() + seconds

    def draw(
        self,
        frame: np.ndarray,
        gesture: Optional[GestureState],
        cursor: Optional[Point],
        fps: float,
        brush_color_name: str,
        brush_size: int,
        prediction: Optional[Tuple[str, float]],
        model_available: bool,
        whiteboard_mode: bool,
    ) -> Dict[str, PaletteAction]:
        output = self._ambient_background(frame, whiteboard_mode)
        actions = self._toolbar(output, brush_color_name)
        self._status_bar(output, gesture, fps, brush_size, prediction, model_available, whiteboard_mode)
        self._reticle(output)

        if cursor:
            mode = gesture.mode if gesture else GestureMode.IDLE
            color = self._mode_color(mode)
            radius = max(10, min(32, brush_size + 6))
            glow_circle(output, cursor, color, radius, intensity=0.9)
            self._cursor_particles(output, cursor, color)

        self._toast(output)
        return actions

    def hit_test_palette(self, point: Point, actions: Dict[str, PaletteAction]) -> Optional[str]:
        x, y = point
        for name, action in actions.items():
            x1, y1, x2, y2 = action.rect
            if x1 <= x <= x2 and y1 <= y <= y2:
                return name
        return None

    def _ambient_background(self, frame: np.ndarray, whiteboard_mode: bool) -> np.ndarray:
        if whiteboard_mode:
            wash = np.full_like(frame, (236, 238, 244))
            return cv2.addWeighted(frame, 0.18, wash, 0.82, 0)

        h, w = frame.shape[:2]
        vignette = np.zeros_like(frame)
        center = (w // 2, h // 2)
        max_radius = int(math.hypot(w, h) * 0.72)
        for radius, color in (
            (max_radius, (4, 6, 12)),
            (int(max_radius * 0.72), (10, 8, 18)),
            (int(max_radius * 0.38), (18, 12, 24)),
        ):
            cv2.circle(vignette, center, radius, color, -1, cv2.LINE_AA)
        return cv2.addWeighted(frame, 0.82, vignette, 0.32, 0)

    def _toolbar(self, frame: np.ndarray, selected: str) -> Dict[str, PaletteAction]:
        h, w = frame.shape[:2]
        overlay = frame.copy()
        x1, y1, x2, y2 = 30, 28, min(w - 30, 680), 112
        rounded_rect(overlay, (x1, y1), (x2, y2), (24, 24, 36), radius=24)
        rounded_rect(overlay, (x1, y1), (x2, y2), (255, 245, 80), radius=24, thickness=1)
        frame[:] = alpha_blend(frame, overlay, 0.58)

        cv2.putText(frame, "AURORA AIR CANVAS", (54, 62), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (245, 245, 255), 1, cv2.LINE_AA)
        cv2.putText(frame, "Draw  Select  Erase  Resize  Recognize", (54, 88), cv2.FONT_HERSHEY_SIMPLEX, 0.46, (165, 170, 190), 1, cv2.LINE_AA)

        actions: Dict[str, PaletteAction] = {}
        start_x = 382
        for i, (name, color) in enumerate(self.config.brush_colors.items()):
            cx = start_x + i * 50
            cy = 70
            if name == selected:
                cv2.circle(frame, (cx, cy), 20, (245, 245, 255), 2, cv2.LINE_AA)
                cv2.circle(frame, (cx, cy), 25, color, 1, cv2.LINE_AA)
            cv2.circle(frame, (cx, cy), 14, color, -1, cv2.LINE_AA)
            actions[name] = PaletteAction(name=name, rect=(cx - 24, cy - 24, cx + 24, cy + 24), color=color)
        return actions

    def _status_bar(
        self,
        frame: np.ndarray,
        gesture: Optional[GestureState],
        fps: float,
        brush_size: int,
        prediction: Optional[Tuple[str, float]],
        model_available: bool,
        whiteboard_mode: bool,
    ) -> None:
        h, w = frame.shape[:2]
        overlay = frame.copy()
        x1, y1, x2, y2 = max(30, w - 390), 28, w - 30, 156
        rounded_rect(overlay, (x1, y1), (x2, y2), (22, 22, 32), radius=24)
        rounded_rect(overlay, (x1, y1), (x2, y2), self.config.palette.neon_purple, radius=24, thickness=1)
        frame[:] = alpha_blend(frame, overlay, 0.55)

        mode = gesture.mode.value if gesture else "No hand"
        mode_color = self._mode_color(gesture.mode if gesture else GestureMode.IDLE)
        cv2.putText(frame, f"MODE  {mode.upper()}", (x1 + 24, y1 + 37), cv2.FONT_HERSHEY_SIMPLEX, 0.6, mode_color, 2, cv2.LINE_AA)
        cv2.putText(frame, f"FPS {fps:04.1f}   BRUSH {brush_size:02d}", (x1 + 24, y1 + 69), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (235, 235, 245), 1, cv2.LINE_AA)
        board = "WHITEBOARD" if whiteboard_mode else "CAMERA"
        model = "CNN READY" if model_available else "TRAIN MODEL"
        cv2.putText(frame, f"{board}   {model}", (x1 + 24, y1 + 98), cv2.FONT_HERSHEY_SIMPLEX, 0.43, (160, 165, 185), 1, cv2.LINE_AA)

        if prediction:
            letter, confidence = prediction
            cv2.putText(frame, f"{letter}  {confidence * 100:05.1f}%", (x2 - 136, y2 - 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, self.config.palette.neon_green, 2, cv2.LINE_AA)

    def _reticle(self, frame: np.ndarray) -> None:
        h, w = frame.shape[:2]
        color = (70, 90, 120)
        for x in range(0, w, 80):
            cv2.line(frame, (x, h - 18), (x + 22, h - 18), color, 1, cv2.LINE_AA)
        cv2.line(frame, (28, h - 36), (w - 28, h - 36), (45, 50, 70), 1, cv2.LINE_AA)

    def _cursor_particles(self, frame: np.ndarray, cursor: Point, color: Color) -> None:
        elapsed = time.perf_counter() - self._start
        for i in range(8):
            angle = elapsed * 2.2 + i * math.tau / 8.0
            radius = 18 + 5 * math.sin(elapsed * 3.0 + i)
            px = int(cursor[0] + math.cos(angle) * radius)
            py = int(cursor[1] + math.sin(angle) * radius)
            cv2.circle(frame, (px, py), 2, color, -1, cv2.LINE_AA)

    def _toast(self, frame: np.ndarray) -> None:
        if time.perf_counter() > self._toast_until:
            return
        h, w = frame.shape[:2]
        overlay = frame.copy()
        text_size = cv2.getTextSize(self._last_toast, cv2.FONT_HERSHEY_SIMPLEX, 0.58, 1)[0]
        x1 = (w - text_size[0]) // 2 - 28
        y1 = h - 96
        x2 = x1 + text_size[0] + 56
        y2 = y1 + 48
        rounded_rect(overlay, (x1, y1), (x2, y2), (25, 25, 38), radius=18)
        rounded_rect(overlay, (x1, y1), (x2, y2), self.config.palette.neon_cyan, radius=18, thickness=1)
        frame[:] = alpha_blend(frame, overlay, 0.68)
        cv2.putText(frame, self._last_toast, (x1 + 28, y1 + 31), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (245, 245, 255), 1, cv2.LINE_AA)

    def _mode_color(self, mode: GestureMode) -> Color:
        return {
            GestureMode.DRAW: self.config.palette.neon_cyan,
            GestureMode.SELECT: self.config.palette.neon_purple,
            GestureMode.ERASE: self.config.palette.neon_red,
            GestureMode.RESIZE: self.config.palette.neon_green,
            GestureMode.CLEAR: self.config.palette.neon_red,
            GestureMode.IDLE: self.config.palette.muted,
        }[mode]
