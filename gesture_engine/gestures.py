from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict

from hand_tracking import HandLandmarks
from utils.geometry import distance


class GestureMode(str, Enum):
    IDLE = "Idle"
    DRAW = "Draw"
    SELECT = "Select"
    ERASE = "Erase"
    RESIZE = "Resize"
    CLEAR = "Clear"


@dataclass
class GestureState:
    mode: GestureMode
    fingers: Dict[str, bool]
    pinch_distance: float
    clear_triggered: bool = False
    brush_delta: int = 0


class GestureEngine:
    def __init__(
        self,
        pinch_threshold_px: int,
        clear_hold_frames: int,
        min_brush_size: int,
        max_brush_size: int,
    ) -> None:
        self.pinch_threshold_px = pinch_threshold_px
        self.clear_hold_frames = clear_hold_frames
        self.min_brush_size = min_brush_size
        self.max_brush_size = max_brush_size
        self._open_palm_frames = 0
        self._last_pinch_distance = 0.0

    def recognize(self, hand: HandLandmarks, current_brush_size: int) -> GestureState:
        fingers = self._finger_states(hand)
        thumb_tip = hand.point(4)
        index_tip = hand.point(8)
        pinch_distance = distance(thumb_tip, index_tip)
        is_pinching = pinch_distance < self.pinch_threshold_px

        all_open = all(fingers.values())
        if all_open:
            self._open_palm_frames += 1
        else:
            self._open_palm_frames = 0

        clear_triggered = self._open_palm_frames == self.clear_hold_frames
        mode = GestureMode.IDLE
        brush_delta = 0

        if clear_triggered:
            mode = GestureMode.CLEAR
        elif is_pinching and fingers["middle"]:
            mode = GestureMode.RESIZE
            if self._last_pinch_distance > 0:
                diff = pinch_distance - self._last_pinch_distance
                if abs(diff) > 2.2:
                    brush_delta = int(diff * 0.28)
            next_size = current_brush_size + brush_delta
            if next_size <= self.min_brush_size or next_size >= self.max_brush_size:
                brush_delta = 0
        elif is_pinching:
            mode = GestureMode.ERASE
        elif fingers["index"] and fingers["middle"] and not fingers["ring"] and not fingers["pinky"]:
            mode = GestureMode.SELECT
        elif fingers["index"] and not fingers["middle"] and not fingers["ring"] and not fingers["pinky"]:
            mode = GestureMode.DRAW

        self._last_pinch_distance = pinch_distance
        return GestureState(
            mode=mode,
            fingers=fingers,
            pinch_distance=pinch_distance,
            clear_triggered=clear_triggered,
            brush_delta=brush_delta,
        )

    def _finger_states(self, hand: HandLandmarks) -> Dict[str, bool]:
        points = hand.points
        wrist = points[0]

        # For thumb, compare horizontal direction against hand label.
        if hand.handedness == "Right":
            thumb_up = points[4][0] < points[3][0]
        else:
            thumb_up = points[4][0] > points[3][0]

        return {
            "thumb": thumb_up,
            "index": distance(points[8], wrist) > distance(points[6], wrist) * 1.08,
            "middle": distance(points[12], wrist) > distance(points[10], wrist) * 1.08,
            "ring": distance(points[16], wrist) > distance(points[14], wrist) * 1.08,
            "pinky": distance(points[20], wrist) > distance(points[18], wrist) * 1.08,
        }
