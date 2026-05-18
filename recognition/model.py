from __future__ import annotations

from pathlib import Path
from typing import Optional, Tuple

import numpy as np

from .preprocess import preprocess_letter


ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


class AlphabetRecognizer:
    def __init__(self, model_path: Path) -> None:
        self.model_path = model_path
        self.model = None
        self.error: Optional[str] = None
        self._load()

    @property
    def available(self) -> bool:
        return self.model is not None

    def predict(self, image_bgr: np.ndarray) -> Optional[Tuple[str, float]]:
        if self.model is None:
            return None

        sample = preprocess_letter(image_bgr)
        batch = np.expand_dims(sample, axis=0)
        probs = self.model.predict(batch, verbose=0)[0]
        index = int(np.argmax(probs))
        return ALPHABET[index], float(probs[index])

    def _load(self) -> None:
        if not self.model_path.exists():
            self.error = f"Model not found at {self.model_path.name}"
            return
        try:
            import tensorflow as tf

            self.model = tf.keras.models.load_model(self.model_path)
            self.error = None
        except Exception as exc:  # pragma: no cover - depends on local ML runtime
            self.model = None
            self.error = str(exc)


def build_cnn_model():
    import tensorflow as tf

    return tf.keras.Sequential(
        [
            tf.keras.layers.Input(shape=(28, 28, 1)),
            tf.keras.layers.Conv2D(32, 3, padding="same", activation="relu"),
            tf.keras.layers.BatchNormalization(),
            tf.keras.layers.MaxPooling2D(),
            tf.keras.layers.Conv2D(64, 3, padding="same", activation="relu"),
            tf.keras.layers.BatchNormalization(),
            tf.keras.layers.MaxPooling2D(),
            tf.keras.layers.Conv2D(128, 3, padding="same", activation="relu"),
            tf.keras.layers.BatchNormalization(),
            tf.keras.layers.Dropout(0.25),
            tf.keras.layers.Flatten(),
            tf.keras.layers.Dense(192, activation="relu"),
            tf.keras.layers.Dropout(0.35),
            tf.keras.layers.Dense(26, activation="softmax"),
        ]
    )
