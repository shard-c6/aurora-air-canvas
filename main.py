from __future__ import annotations

import argparse
from typing import Optional, Tuple

import cv2
import numpy as np

from config import AppConfig
from drawing_engine import DrawingCanvas
from gesture_engine import GestureEngine, GestureMode, GestureState
from hand_tracking import HandTracker
from recognition import AlphabetRecognizer
from ui import FuturisticHUD
from utils.fps import FPSCounter
from utils.geometry import clamp, midpoint


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Aurora Air Canvas - hand tracked drawing and alphabet recognition")
    parser.add_argument("--camera", type=int, default=0, help="Webcam index")
    parser.add_argument("--width", type=int, default=1280, help="Camera capture width")
    parser.add_argument("--height", type=int, default=720, help="Camera capture height")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = AppConfig(camera_index=args.camera, frame_width=args.width, frame_height=args.height)
    config.save_dir.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(config.camera_index)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.frame_width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.frame_height)
    cap.set(cv2.CAP_PROP_FPS, 60)

    if not cap.isOpened():
        raise RuntimeError("Could not open webcam. Try --camera 1 or check camera permissions.")

    tracker = HandTracker(
        max_num_hands=config.max_num_hands,
        detection_confidence=config.detection_confidence,
        tracking_confidence=config.tracking_confidence,
        smoothing=config.landmark_smoothing,
    )
    gestures = GestureEngine(
        pinch_threshold_px=config.pinch_threshold_px,
        clear_hold_frames=config.clear_hold_frames,
        min_brush_size=config.min_brush_size,
        max_brush_size=config.max_brush_size,
    )
    recognizer = AlphabetRecognizer(config.model_path)
    hud = FuturisticHUD(config)
    fps_counter = FPSCounter()

    ok, frame = cap.read()
    if not ok:
        raise RuntimeError("Webcam opened but did not return frames.")

    frame = cv2.flip(frame, 1)
    h, w = frame.shape[:2]
    canvas = DrawingCanvas(w, h, stroke_smoothing=config.stroke_smoothing)

    brush_color_name = "Cyan"
    brush_color = config.brush_colors[brush_color_name]
    brush_size = config.brush_size
    prediction: Optional[Tuple[str, float]] = None
    recognize_cooldown = 0
    whiteboard_mode = False
    palette_actions = {}

    hud.notify("Pinch while middle finger is raised to resize brush")

    while True:
        ok, frame = cap.read()
        if not ok:
            break

        frame = cv2.flip(frame, 1)
        h, w = frame.shape[:2]
        canvas.resize(w, h)

        hand = tracker.detect(frame)
        gesture: Optional[GestureState] = None
        cursor = None

        if hand:
            index_tip = hand.point(8)
            thumb_tip = hand.point(4)
            cursor = index_tip
            gesture = gestures.recognize(hand, brush_size)

            if gesture.brush_delta:
                brush_size = clamp(
                    brush_size + gesture.brush_delta,
                    config.min_brush_size,
                    config.max_brush_size,
                )

            if gesture.clear_triggered:
                canvas.clear()
                prediction = None
                hud.notify("Canvas cleared")

            if gesture.mode == GestureMode.DRAW:
                canvas.add_point(index_tip, brush_color, brush_size, eraser=False)
            elif gesture.mode == GestureMode.ERASE:
                canvas.add_point(midpoint(index_tip, thumb_tip), brush_color, config.eraser_size, eraser=True)
            else:
                canvas.finish_stroke()

            if gesture.mode == GestureMode.SELECT:
                selected = hud.hit_test_palette(index_tip, palette_actions)
                if selected and selected != brush_color_name:
                    brush_color_name = selected
                    brush_color = config.brush_colors[selected]
                    hud.notify(f"Brush color: {brush_color_name}")
        else:
            canvas.finish_stroke()

        if recognize_cooldown > 0:
            recognize_cooldown -= 1

        display = frame.copy()
        if whiteboard_mode:
            display[:] = (236, 238, 244)
        display = canvas.composite(display)
        fps = fps_counter.tick()
        palette_actions = hud.draw(
            display,
            gesture,
            cursor,
            fps,
            brush_color_name,
            brush_size,
            prediction,
            recognizer.available,
            whiteboard_mode,
        )

        cv2.imshow("Aurora Air Canvas", display)
        key = cv2.waitKey(1) & 0xFF

        if key in (ord("q"), 27):
            break
        if key == ord("c"):
            canvas.clear()
            prediction = None
            hud.notify("Canvas cleared")
        elif key == ord("z"):
            canvas.undo()
            hud.notify("Undo")
        elif key == ord("y"):
            canvas.redo()
            hud.notify("Redo")
        elif key == ord("s"):
            output = canvas.export(config.save_dir)
            hud.notify(f"Saved {output.name}")
        elif key == ord("w"):
            whiteboard_mode = not whiteboard_mode
            hud.notify("Whiteboard mode" if whiteboard_mode else "Camera mode")
        elif key in (ord(" "), ord("r")) and recognize_cooldown == 0:
            crop = canvas.crop_for_recognition()
            if crop is None:
                hud.notify("Draw a letter first")
            elif not recognizer.available:
                hud.notify("Train model: python scripts/train_emnist.py")
            else:
                prediction = recognizer.predict(crop)
                if prediction:
                    letter, confidence = prediction
                    hud.notify(f"Predicted {letter} with {confidence * 100:.1f}% confidence")
            recognize_cooldown = config.recognize_cooldown_frames

    tracker.close()
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
