"""Dentora periapical segmentation API (v2: E1 + E7 ensemble).

Run:   uvicorn main:app --host 0.0.0.0 --port 8000
Env:   DENTORA_MODEL_DIR (default ./model), DENTORA_DEVICE (default "cpu"; "0" = first GPU)
"""
import os
from pathlib import Path

import cv2
import numpy as np
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import Response

from dentora_periapical import PeriapicalSegmenter

MODEL_DIR = Path(os.getenv("DENTORA_MODEL_DIR", Path(__file__).parent / "model"))
DEVICE = os.getenv("DENTORA_DEVICE", "cpu")
MAX_BYTES = 25 * 1024 * 1024

app = FastAPI(title="Dentora Periapical Segmentation", version="2.0.0")
seg = PeriapicalSegmenter(MODEL_DIR, device=int(DEVICE) if DEVICE.isdigit() else DEVICE)  # loaded once


def _decode(file: UploadFile) -> np.ndarray:
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "Image larger than 25 MB")
    # IMREAD_UNCHANGED keeps 16-bit radiographs intact; preprocessing normalises them as in training
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise HTTPException(400, "Unreadable image file")
    return img


@app.get("/health")
def health():
    return {"status": "ok", "model_version": seg.version, "models": [n for n, _ in seg.models],
            "preprocessing": seg.pipeline, "classes": seg.class_names,
            "thresholds": {seg.class_names[c]: t for c, t in seg.thresholds.items()}}


@app.post("/predict")
def predict(file: UploadFile = File(...),
            min_conf: float | None = Query(None, ge=0.01, le=1.0,
                                           description="Optional single threshold for all classes "
                                                       "(overrides the validated per-class thresholds)")):
    """JSON: detections (class, confidence, bbox, polygon, area), per-X-ray summary + alerts, disclaimer."""
    return seg.predict(_decode(file), min_conf=min_conf)


@app.post("/predict/overlay")
def predict_overlay(file: UploadFile = File(...)):
    """The radiograph with the predicted segmentations drawn on it (JPEG)."""
    img = _decode(file)
    ok, jpg = cv2.imencode(".jpg", seg.render(seg.predict(img), img), [cv2.IMWRITE_JPEG_QUALITY, 90])
    return Response(jpg.tobytes(), media_type="image/jpeg")
