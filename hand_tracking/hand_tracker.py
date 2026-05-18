from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Tuple

import cv2
import mediapipe as mp
import numpy as np


Point = Tuple[int, int]


FINGERTIP_IDS = {
    "thumb": 4,
    "index": 8,
    "middle": 12,
    "ring": 16,
    "pinky": 20,
}


@dataclass
class HandLandmarks:
    points: List[Point]
    handedness: str
    raw_world: Optional[np.ndarray] = None

    def point(self, landmark_id: int) -> Point:
        return self.points[landmark_id]

    @property
    def fingertips(self) -> Dict[str, Point]:
        return {name: self.points[idx] for name, idx in FINGERTIP_IDS.items()}


class LandmarkSmoother:
    """Applies lightweight exponential smoothing to reduce fingertip jitter."""

    def __init__(self, alpha: float) -> None:
        self.alpha = alpha
        self._previous: Optional[np.ndarray] = None

    def reset(self) -> None:
        self._previous = None

    def smooth(self, points: Iterable[Point]) -> List[Point]:
        current = np.array(list(points), dtype=np.float32)
        if self._previous is None:
            self._previous = current
            return [(int(x), int(y)) for x, y in current]

        smoothed = self.alpha * current + (1.0 - self.alpha) * self._previous
        self._previous = smoothed
        return [(int(x), int(y)) for x, y in smoothed]


class HandTracker:
    def __init__(
        self,
        max_num_hands: int = 1,
        detection_confidence: float = 0.72,
        tracking_confidence: float = 0.65,
        smoothing: float = 0.42,
    ) -> None:
        self._hands = mp.solutions.hands.Hands(
            static_image_mode=False,
            max_num_hands=max_num_hands,
            model_complexity=1,
            min_detection_confidence=detection_confidence,
            min_tracking_confidence=tracking_confidence,
        )
        self._smoother = LandmarkSmoother(smoothing)
        self._last_seen_frames = 0

    def detect(self, frame_bgr: np.ndarray) -> Optional[HandLandmarks]:
        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        frame_rgb.flags.writeable = False
        result = self._hands.process(frame_rgb)

        if not result.multi_hand_landmarks:
            self._last_seen_frames += 1
            if self._last_seen_frames > 6:
                self._smoother.reset()
            return None

        self._last_seen_frames = 0
        h, w = frame_bgr.shape[:2]
        landmarks = result.multi_hand_landmarks[0]
        points = [(int(lm.x * w), int(lm.y * h)) for lm in landmarks.landmark]
        points = self._smoother.smooth(points)

        handedness = "Unknown"
        if result.multi_handedness:
            handedness = result.multi_handedness[0].classification[0].label

        world = None
        if result.multi_hand_world_landmarks:
            world = np.array(
                [[lm.x, lm.y, lm.z] for lm in result.multi_hand_world_landmarks[0].landmark],
                dtype=np.float32,
            )

        return HandLandmarks(points=points, handedness=handedness, raw_world=world)

    def close(self) -> None:
        self._hands.close()
