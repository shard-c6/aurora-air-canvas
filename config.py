from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Tuple


ROOT_DIR = Path(__file__).resolve().parent
MODELS_DIR = ROOT_DIR / "models"
EXPORTS_DIR = ROOT_DIR / "exports"


Color = Tuple[int, int, int]


@dataclass(frozen=True)
class Palette:
    background: Color = (12, 12, 18)
    panel: Color = (28, 28, 40)
    panel_highlight: Color = (90, 240, 255)
    neon_cyan: Color = (255, 245, 80)
    neon_purple: Color = (255, 85, 210)
    neon_blue: Color = (255, 120, 60)
    neon_green: Color = (125, 255, 90)
    neon_red: Color = (80, 80, 255)
    white: Color = (245, 245, 255)
    muted: Color = (160, 165, 185)


@dataclass
class AppConfig:
    camera_index: int = 0
    frame_width: int = 1280
    frame_height: int = 720
    max_num_hands: int = 1
    detection_confidence: float = 0.72
    tracking_confidence: float = 0.65
    landmark_smoothing: float = 0.42
    brush_size: int = 8
    min_brush_size: int = 3
    max_brush_size: int = 42
    eraser_size: int = 42
    stroke_smoothing: float = 0.35
    pinch_threshold_px: int = 48
    clear_hold_frames: int = 18
    recognize_cooldown_frames: int = 20
    save_dir: Path = EXPORTS_DIR
    model_path: Path = MODELS_DIR / "emnist_cnn.keras"
    palette: Palette = field(default_factory=Palette)
    brush_colors: Dict[str, Color] = field(
        default_factory=lambda: {
            "Cyan": (255, 245, 80),
            "Purple": (255, 85, 210),
            "Green": (125, 255, 90),
            "White": (245, 245, 255),
            "Red": (80, 80, 255),
        }
    )
