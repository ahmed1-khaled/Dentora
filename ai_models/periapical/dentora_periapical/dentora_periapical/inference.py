"""Backend-ready inference for the Dentora periapical segmentation model (v2: two-model ensemble).

Example
-------
>>> from dentora_periapical.inference import PeriapicalSegmenter
>>> seg = PeriapicalSegmenter("model")              # folder holding model_card.json + weights/
>>> result = seg.predict("some_iopa.jpg")          # JSON-serialisable dict
>>> overlay = seg.render(result, "some_iopa.jpg")   # BGR uint8 visualisation

``model/model_card.json`` lists the weights files, the preprocessing pipeline, the input size,
the merge rule and the per-class confidence thresholds selected on the validation split.
Keeping them together prevents train/serve skew.

v2 pipeline (identical to the evaluation that produced the reported test numbers):
  1. preprocess the X-ray (8-bit grayscale, same code as training)
  2. run every model in the card (E1 = YOLO11s-seg, E7 = YOLOv8s-seg started from the
     teammate's panoramic MOPG-7 model) at 640 px
  3. keep detections at/above the per-class threshold
  4. merge: per class, sort by confidence and drop a detection whose mask overlaps an already
     kept one with IoU >= 0.5 (the more confident one wins)
  5. per-X-ray summary: a class is "suspected" if at least one detection of it survives
"""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

from . import config as C
from .preprocess import preprocess, load_radiograph, to_gray8

DISCLAIMER = ("Decision-support output only. Segmentations are produced by a machine-learning model "
              "trained on a limited dataset and must be reviewed by a qualified dental professional.")


def _mask_crop(poly: np.ndarray, h: int, w: int):
    """Polygon (pixel coords) -> (boolean mask cropped to its bounding box, (y0, x0))."""
    if len(poly) < 3:
        return np.zeros((0, 0), bool), (0, 0)
    pts = np.round(np.asarray(poly, np.float64)).astype(np.int32)
    pts[:, 0] = pts[:, 0].clip(0, w - 1); pts[:, 1] = pts[:, 1].clip(0, h - 1)
    x0, y0 = pts.min(0); x1, y1 = pts.max(0)
    m = np.zeros((y1 - y0 + 1, x1 - x0 + 1), np.uint8)
    cv2.fillPoly(m, [pts - [x0, y0]], 1)
    return m.astype(bool), (int(y0), int(x0))


def _mask_iou(a, b) -> float:
    (ma, (ya, xa)), (mb, (yb, xb)) = a, b
    y0, x0 = max(ya, yb), max(xa, xb)
    y1, x1 = min(ya + ma.shape[0], yb + mb.shape[0]), min(xa + ma.shape[1], xb + mb.shape[1])
    if y1 <= y0 or x1 <= x0:
        return 0.0
    inter = int((ma[y0 - ya:y1 - ya, x0 - xa:x1 - xa] & mb[y0 - yb:y1 - yb, x0 - xb:x1 - xb]).sum())
    return inter / max(int(ma.sum()) + int(mb.sum()) - inter, 1)


class PeriapicalSegmenter:
    def __init__(self, model_dir: str | Path = "model", device: str | int | None = None):
        from ultralytics import YOLO

        self.model_dir = Path(model_dir)
        card_path = self.model_dir / "model_card.json"
        if not card_path.exists():
            raise FileNotFoundError(f"model_card.json not found in {self.model_dir}")
        self.card = json.loads(card_path.read_text())
        self.version = self.card.get("version", "?")
        self.pipeline = self.card["preprocessing"]
        self.imgsz = int(self.card["imgsz"])
        self.class_names = {int(k): v for k, v in self.card["class_names"].items()}
        self.thresholds = {int(k): float(v) for k, v in self.card["conf_thresholds"].items()}
        self.merge_iou = float(self.card.get("merge", {}).get("mask_iou", 0.5))
        self.nms_iou = float(self.card.get("nms_iou", C.NMS_IOU))
        self.device = device
        self.models = []                                   # [(name, YOLO)]
        for m in self.card["models"]:
            model = YOLO(str(self.model_dir / m["weights"]), task="segment")
            names = {int(k): v for k, v in (model.names or {}).items()}
            if names and names != self.class_names:
                raise ValueError(f"Class map mismatch in {m['weights']}: {names} vs card {self.class_names}")
            self.models.append((m["name"], model))

    def _detections(self, name, model, img, thr: dict) -> list[dict]:
        h, w = img.shape[:2]
        r = model.predict(img, imgsz=self.imgsz, conf=min(thr.values()), iou=self.nms_iou,
                          retina_masks=False, device=self.device, verbose=False)[0]
        out = []
        if r.masks is None:
            return out
        for k in range(len(r.boxes)):
            c = int(r.boxes.cls[k]); conf = float(r.boxes.conf[k])
            if conf < thr[c]:
                continue
            poly = r.masks.xy[k]
            area = float(cv2.contourArea(poly.astype(np.float32))) if len(poly) >= 3 else 0.0
            out.append(dict(
                class_id=c, class_name=self.class_names[c], confidence=round(conf, 4),
                bbox_xyxy=[round(float(v), 1) for v in r.boxes.xyxy[k].tolist()],
                polygon=np.round(poly, 1).tolist(), area_px=round(area, 1),
                area_fraction=round(area / (h * w), 6), source_model=name,
                _conf=conf, _mask=_mask_crop(poly, h, w)))
        return out

    def _merge(self, dets: list[dict]) -> list[dict]:
        keep = []
        for d in sorted(dets, key=lambda d: -d["_conf"]):
            if all(q["class_id"] != d["class_id"] or _mask_iou(d["_mask"], q["_mask"]) < self.merge_iou
                   for q in keep):
                keep.append(d)
        for d in keep:
            del d["_conf"], d["_mask"]
        return keep

    def predict(self, image: str | Path | np.ndarray, min_conf: float | None = None) -> dict:
        """Run inference. ``image``: file path or decoded array (BGR / gray, 8- or 16-bit).

        Detections below the per-class operating threshold are dropped unless ``min_conf``
        is given (then a single global threshold is used, e.g. for high-sensitivity review).
        """
        thr = dict(self.thresholds) if min_conf is None else {c: float(min_conf) for c in self.class_names}
        img = preprocess(image, self.pipeline)
        h, w = img.shape[:2]
        dets = self._merge([d for name, m in self.models for d in self._detections(name, m, img, thr)])
        summary = {}
        for c, n in self.class_names.items():
            mine = [d["confidence"] for d in dets if d["class_id"] == c]
            summary[n] = dict(suspected=bool(mine), count=len(mine), max_confidence=max(mine) if mine else None)
        alerts = [f"{n.replace('_', ' ')} suspected - please review" for n, s in summary.items()
                  if s["suspected"] and n != "Restoration"]
        return dict(image_size=[w, h], model_version=self.version,
                    models=[name for name, _ in self.models], preprocessing=self.pipeline,
                    thresholds={self.class_names[c]: t for c, t in thr.items()},
                    detections=dets, counts={n: s["count"] for n, s in summary.items()},
                    summary=summary, alerts=alerts, disclaimer=DISCLAIMER)

    def render(self, result: dict, image, alpha: float = 0.40) -> np.ndarray:
        # same 8-bit grayscale conversion as preprocessing (handles 16-bit, colour and HxWx1 input)
        gray = load_radiograph(image) if isinstance(image, (str, Path)) else to_gray8(image)
        vis = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR) if gray.ndim == 2 else gray.copy()
        over = vis.copy()
        for d in result["detections"]:
            rgb = C.CLASS_COLORS[d["class_id"]]; bgr = rgb[::-1]
            pts = np.asarray(d["polygon"], np.int32)
            if len(pts) >= 3:
                cv2.fillPoly(over, [pts], bgr)
                cv2.polylines(vis, [pts], True, bgr, 2)
            x1, y1 = map(int, d["bbox_xyxy"][:2])
            cv2.putText(vis, f'{d["class_name"]} {d["confidence"]:.2f}', (x1, max(y1 - 6, 12)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, bgr, 2, cv2.LINE_AA)
        return cv2.addWeighted(over, alpha, vis, 1 - alpha, 0)
