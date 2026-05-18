from __future__ import annotations

import argparse
import sys
from pathlib import Path

import tensorflow as tf
import tensorflow_datasets as tfds

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from recognition.model import build_cnn_model


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train the Aurora Air Canvas EMNIST A-Z recognizer.")
    parser.add_argument("--epochs", type=int, default=12)
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument("--output", type=Path, default=Path("models/emnist_cnn.keras"))
    parser.add_argument("--limit-train", type=int, default=0, help="Optional sample cap for quick smoke tests")
    return parser.parse_args()


def normalize_emnist(sample):
    image = tf.cast(sample["image"], tf.float32) / 255.0

    # EMNIST images are commonly stored transposed relative to webcam drawings.
    image = tf.image.transpose(image)
    image = tf.image.flip_left_right(image)

    label = tf.cast(sample["label"] - 1, tf.int32)
    return image, tf.one_hot(label, 26)


def main() -> None:
    args = parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)

    train_ds, test_ds = tfds.load(
        "emnist/letters",
        split=["train", "test"],
        shuffle_files=True,
        as_supervised=False,
    )

    if args.limit_train:
        train_ds = train_ds.take(args.limit_train)

    autotune = tf.data.AUTOTUNE
    train_ds = (
        train_ds.map(normalize_emnist, num_parallel_calls=autotune)
        .shuffle(8192)
        .batch(args.batch_size)
        .prefetch(autotune)
    )
    test_ds = test_ds.map(normalize_emnist, num_parallel_calls=autotune).batch(args.batch_size).prefetch(autotune)

    model = build_cnn_model()
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=1e-3),
        loss="categorical_crossentropy",
        metrics=["accuracy"],
    )

    callbacks = [
        tf.keras.callbacks.ModelCheckpoint(args.output, monitor="val_accuracy", save_best_only=True),
        tf.keras.callbacks.ReduceLROnPlateau(monitor="val_loss", factor=0.35, patience=2),
        tf.keras.callbacks.EarlyStopping(monitor="val_accuracy", patience=4, restore_best_weights=True),
    ]

    model.fit(train_ds, validation_data=test_ds, epochs=args.epochs, callbacks=callbacks)
    model.save(args.output)
    print(f"Saved model to {args.output.resolve()}")


if __name__ == "__main__":
    main()
