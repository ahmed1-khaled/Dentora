"""Radiograph preprocessing - the exact same code path is used for training data
preparation and for backend inference (see ``inference.py``).

Design decisions (measured in the notebook EDA):
* The raw set mixes 8-bit RGB (often colour-tinted), 8-bit L and 16-bit grayscale PNGs.
  Radiographs carry no colour information, so every image is mapped to a single
  8-bit luminance channel. This removes a spurious, sensor-dependent colour cue.
* 16-bit images are rescaled with a robust (0.5-99.5 percentile) window instead of
  OpenCV's implicit ``>> 8``, which preserves contrast regardless of the bit range used.
* Optional CLAHE (contrast-limited adaptive histogram equalisation) boosts local
  contrast at the enamel/dentine and periapical-bone level, where caries and
  periapical radiolucencies live. Whether it helps is decided empirically (E1 vs E2).
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

import cv2
import numpy as np


def load_radiograph(path: str | Path) -> np.ndarray:
    """Read any supported image (8/16-bit, gray/RGB/RGBA) as an 8-bit single-channel array."""
    data = np.fromfile(str(path), dtype=np.uint8)            # unicode-safe on Windows
    img = cv2.imdecode(data, cv2.IMREAD_UNCHANGED)
    if img is None:
        raise ValueError(f"Unreadable image: {path}")
    return to_gray8(img)


def to_gray8(img: np.ndarray) -> np.ndarray:
    """Convert an arbitrary decoded image (BGR order for colour) to 8-bit grayscale."""
    if img.ndim == 3 and img.shape[2] == 1:                  # some OpenCV builds return HxWx1
        img = img[..., 0]
    if img.ndim == 3:
        if img.shape[2] == 4:
            img = img[..., :3]
        img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    if img.dtype != np.uint8:
        img = img.astype(np.float32)
        lo, hi = np.percentile(img, (0.5, 99.5))
        img = np.clip((img - lo) / max(hi - lo, 1e-6), 0, 1) * 255.0
        img = img.astype(np.uint8)
    return img


def apply_clahe(gray: np.ndarray, clip_limit: float = 2.0, tile: int = 8) -> np.ndarray:
    return cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=(tile, tile)).apply(gray)


def pipeline_gray(gray: np.ndarray) -> np.ndarray:
    return gray


def pipeline_clahe(gray: np.ndarray) -> np.ndarray:
    return apply_clahe(gray, 2.0, 8)


PIPELINES: dict[str, Callable[[np.ndarray], np.ndarray]] = {
    "gray": pipeline_gray,
    "clahe": pipeline_clahe,
}


def preprocess(img_or_path, pipeline: str = "clahe") -> np.ndarray:
    """Full preprocessing -> 3-channel uint8 BGR image ready for the YOLO model.

    Accepts a file path or an already decoded array (BGR/gray, 8 or 16 bit).
    """
    gray = load_radiograph(img_or_path) if isinstance(img_or_path, (str, Path)) else to_gray8(img_or_path)
    out = PIPELINES[pipeline](gray)
    return cv2.cvtColor(out, cv2.COLOR_GRAY2BGR)


def image_quality_stats(gray: np.ndarray) -> dict:
    """Cheap per-image descriptors used in the EDA (exposure, contrast, sharpness)."""
    g = gray.astype(np.float32)
    return dict(
        mean=float(g.mean()), std=float(g.std()),
        p1=float(np.percentile(g, 1)), p99=float(np.percentile(g, 99)),
        dynamic_range=float(np.percentile(g, 99) - np.percentile(g, 1)),
        sharpness=float(cv2.Laplacian(gray, cv2.CV_64F).var()),
        rms_contrast=float(g.std() / 255.0),
    )
