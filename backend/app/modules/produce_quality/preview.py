"""Optional, non-persisted research preview of the recorded citrus quality baseline."""

import hashlib
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps

LABELS = ("fresh", "spoiled")
CHECKPOINT_SHA256 = "328413f25bd9472270454e86eac7358e7f219afb7b5409aa4b630f252ad80bd2"


@lru_cache(maxsize=1)
def _model(path: str):
    checkpoint = Path(path)
    if hashlib.sha256(checkpoint.read_bytes()).hexdigest() != CHECKPOINT_SHA256:
        raise ValueError("Citrus checkpoint checksum does not match the recorded baseline")

    import tensorflow as tf

    return tf.keras.models.load_model(checkpoint, compile=False)


def predict_scores(path: str, jpeg: bytes) -> list[float]:
    """Return the raw two-class scores for one uploaded image."""
    import numpy as np
    import tensorflow as tf

    # Match the training notebook: RGB pixels in 0-255, then resize with padding.
    # The validated bytes are decoded directly to avoid a second lossy JPEG encode.
    image = np.asarray(
        ImageOps.exif_transpose(Image.open(BytesIO(jpeg))).convert("RGB")
    )
    batch = tf.expand_dims(tf.image.resize_with_pad(image, 224, 224), 0)
    scores = _model(path)(batch, training=False).numpy()[0]
    if scores.shape != (len(LABELS),) or not np.all(np.isfinite(scores)):
        raise ValueError("Citrus checkpoint returned invalid scores")
    return [float(score) for score in scores]


def predict_quality(path: str, jpeg: bytes) -> str:
    """Return only the winning label; raw scores stay out of the API response."""
    scores = predict_scores(path, jpeg)
    return LABELS[int(max(range(len(scores)), key=scores.__getitem__))]
