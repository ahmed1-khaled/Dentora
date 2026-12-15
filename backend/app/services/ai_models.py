"""
Unified local AI model manager for Dentora:
- Bitewing: YOLOv8/11 segmentation with 2x2 overlapping tiles (tile_fraction=0.60, global NMS IoU=0.02, conf>=0.17)
- Panoramic: YOLOv8s detection across 7 MOPG-7 dental findings classes (imgsz=640, iou=0.60, conf>=0.30)
- Periapical: Two-model ensemble (E1 + E7) via dentora_periapical.PeriapicalSegmenter
"""
from __future__ import annotations

import json
import logging
import os
import sys
import threading
import time
from pathlib import Path

import cv2
import numpy as np
import torch
from PIL import Image

from ..config import settings
from ..schemas import FindingIn

logger = logging.getLogger("dentora")

# Keep Ultralytics settings inside backend workspace instead of user AppData
_YOLO_DIR = Path(__file__).resolve().parent.parent.parent / ".ultralytics"
_YOLO_DIR.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("YOLO_CONFIG_DIR", str(_YOLO_DIR))

from ultralytics import YOLO  # noqa: E402

_PERIAPICAL_PKG_DIR = settings.ai_models_dir / "periapical" / "dentora_periapical"
if _PERIAPICAL_PKG_DIR.is_dir() and str(_PERIAPICAL_PKG_DIR) not in sys.path:
    sys.path.insert(0, str(_PERIAPICAL_PKG_DIR))

from dentora_periapical.inference import PeriapicalSegmenter  # noqa: E402

PANORAMIC_NOTES = {
    "caries": "Possible tooth decay. Needs clinical check.",
    "missing teeth": "Missing tooth / teeth in this area.",
    "broken down teeth": "Tooth with a badly broken crown or root. May need treatment or extraction.",
    "wisdom teeth": "Wisdom tooth seen here. Check its position and nearby teeth.",
    "dental crown": "Crown from a previous treatment.",
    "root canal": "Tooth with previous root canal treatment.",
    "no target findings": "The system did not find any of the target conditions.",
}

PANORAMIC_COLORS_BGR = {
    0: (255, 165, 0),    # Missing Teeth - cyan/orange
    1: (200, 120, 40),   # Dental Crown - blue
    2: (180, 100, 220),  # Root Canal - purple
    3: (60, 60, 235),    # Caries - red
    4: (40, 120, 255),   # Broken Down Teeth - orange-red
    5: (60, 200, 220),   # Wisdom Teeth - yellow
    6: (80, 190, 90),    # No Target Findings - green
}

PERIAPICAL_CLASS_LABELS = {
    "Caries": ("Dental Caries", "Detected"),
    "Lesion_Periapical": ("Periapical Lesion", "Detected"),
    "Restoration": ("Dental Restoration", "Previous Treatment"),
}


def _resolve_device() -> str | int:
    raw = (settings.ai_device or "auto").strip().lower()
    if raw == "auto":
        return 0 if torch.cuda.is_available() else "cpu"
    return int(raw) if raw.isdigit() else raw


def _box_area(b: list[float]) -> float:
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def _box_iou(a: list[float], b: list[float]) -> float:
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    union = _box_area(a) + _box_area(b) - inter
    return inter / union if union > 0 else 0.0


def _nms_rows(rows: list[dict], iou_threshold: float) -> list[dict]:
    rows = sorted(rows, key=lambda r: r["confidence"], reverse=True)
    kept: list[dict] = []
    for row in rows:
        if all(_box_iou(row["bbox"], other["bbox"]) < iou_threshold for other in kept):
            kept.append(row)
    return kept


def _axis_positions(length: int, tile_length: int, grid: int) -> list[int]:
    max_start = max(0, length - tile_length)
    if grid <= 1:
        return [0]
    return sorted({int(round(i * max_start / (grid - 1))) for i in range(grid)})


def _approx_quadrant(norm_box: list[float]) -> int:
    cx = (norm_box[0] + norm_box[2]) / 2.0
    cy = (norm_box[1] + norm_box[3]) / 2.0
    return {(True, True): 1, (False, True): 2, (False, False): 3, (True, False): 4}[
        (cx < 0.5, cy < 0.5)
    ]


class DentoraModelRegistry:
    """Lazy-loading, thread-safe registry for Bitewing, Panoramic, and Periapical models."""

    def __init__(self) -> None:
        self._load_lock = threading.Lock()
        self._infer_lock = threading.Lock()
        self._device = _resolve_device()
        self._bitewing_model: YOLO | None = None
        self._bitewing_cfg: dict | None = None
        self._panoramic_model: YOLO | None = None
        self._periapical_seg: PeriapicalSegmenter | None = None
        self._load_errors: dict[str, str] = {}

    def _get_bitewing(self) -> tuple[YOLO, dict]:
        if self._bitewing_model is not None and self._bitewing_cfg is not None:
            return self._bitewing_model, self._bitewing_cfg
        with self._load_lock:
            if self._bitewing_model is None:
                bw_dir = settings.ai_models_dir / "bitewing"
                cfg_path = bw_dir / "inference_config.json"
                cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.is_file() else {}
                weights_path = bw_dir / cfg.get("model_file", "best.pt")
                if not weights_path.is_file():
                    raise FileNotFoundError(f"Bitewing weights not found at {weights_path}")
                self._bitewing_model = YOLO(str(weights_path))
                self._bitewing_cfg = cfg
                logger.info("Loaded Bitewing model from %s", weights_path)
        return self._bitewing_model, self._bitewing_cfg  # type: ignore[return-value]

    def _get_panoramic(self) -> YOLO:
        if self._panoramic_model is not None:
            return self._panoramic_model
        with self._load_lock:
            if self._panoramic_model is None:
                weights_path = (
                    settings.ai_models_dir
                    / "panoramic"
                    / "Dentora Panoramic Model"
                    / "dentora_best.pt"
                )
                if not weights_path.is_file():
                    raise FileNotFoundError(f"Panoramic weights not found at {weights_path}")
                self._panoramic_model = YOLO(str(weights_path))
                logger.info("Loaded Panoramic model from %s", weights_path)
        return self._panoramic_model

    def _get_periapical(self) -> PeriapicalSegmenter:
        if self._periapical_seg is not None:
            return self._periapical_seg
        with self._load_lock:
            if self._periapical_seg is None:
                model_dir = settings.ai_models_dir / "periapical" / "dentora_periapical" / "model"
                if not (model_dir / "model_card.json").is_file():
                    raise FileNotFoundError(f"Periapical model_card.json not found in {model_dir}")
                self._periapical_seg = PeriapicalSegmenter(model_dir, device=self._device)
                logger.info("Loaded Periapical ensemble from %s", model_dir)
        return self._periapical_seg

    def preload_all(self) -> None:
        t0 = time.perf_counter()
        for name, loader in (
            ("bitewing", self._get_bitewing),
            ("panoramic", self._get_panoramic),
            ("periapical", self._get_periapical),
        ):
            try:
                loader()
                self._load_errors.pop(name, None)
            except Exception as exc:
                self._load_errors[name] = str(exc)
                logger.exception("Failed to preload %s model", name)
        logger.info("AI model preload finished in %.2fs", time.perf_counter() - t0)

    def status(self) -> dict:
        return {
            "device": str(self._device),
            "models_loaded": {
                "Bitewing": self._bitewing_model is not None,
                "Panoramic": self._panoramic_model is not None,
                "Periapical": self._periapical_seg is not None,
            },
            "errors": dict(self._load_errors),
        }

    def analyze(self, image_path: Path, xray_type: str) -> tuple[list[FindingIn], str | None]:
        """Run the matching model for xray_type and save an annotated preview image."""
        annotated_path = image_path.with_name(f"{image_path.stem}_annotated.jpg")
        with self._infer_lock:
            if xray_type == "Bitewing":
                findings, annotated_bgr = self._run_bitewing(image_path)
            elif xray_type == "Periapical":
                findings, annotated_bgr = self._run_periapical(image_path)
            else:
                findings, annotated_bgr = self._run_panoramic(image_path)

        annotated_rel: str | None = None
        if annotated_bgr is not None:
            ok, encoded = cv2.imencode(".jpg", annotated_bgr, [cv2.IMWRITE_JPEG_QUALITY, 90])
            if ok:
                annotated_path.write_bytes(encoded.tobytes())
                resolved_ann = annotated_path.resolve()
                if resolved_ann.is_relative_to(settings.upload_dir):
                    annotated_rel = resolved_ann.relative_to(settings.upload_dir).as_posix()
                else:
                    annotated_rel = resolved_ann.as_posix()

        return findings, annotated_rel

    def _run_bitewing(self, image_path: Path) -> tuple[list[FindingIn], np.ndarray]:
        model, cfg = self._get_bitewing()
        proto = cfg.get("inference_protocol", {})
        imgsz = int(proto.get("imgsz", 640))
        grid_cfg = proto.get("tile_grid", [2, 2])
        grid_x, grid_y = int(grid_cfg[0]), int(grid_cfg[1])
        tile_fraction = float(proto.get("tile_fraction", 0.60))
        nms_iou = float(proto.get("cross_tile_global_nms_iou", 0.02))
        conf_floor = float(proto.get("per_tile_confidence_floor", 0.001))
        max_det = int(proto.get("per_tile_max_det", 200))
        augment = bool(proto.get("augment", False))
        conf_thr = float(cfg.get("validation", {}).get("confidence_threshold", 0.17))

        with Image.open(image_path) as im:
            rgb_img = im.convert("RGB")
        w, h = rgb_img.size

        tw = max(2, int(round(w * tile_fraction)))
        th = max(2, int(round(h * tile_fraction)))
        x_starts = _axis_positions(w, tw, grid_x)
        y_starts = _axis_positions(h, th, grid_y)

        tiles: list[np.ndarray] = []
        offsets: list[tuple[int, int]] = []
        for y0 in y_starts:
            for x0 in x_starts:
                tiles.append(np.asarray(rgb_img.crop((x0, y0, x0 + tw, y0 + th))))
                offsets.append((x0, y0))

        results = model.predict(
            source=tiles,
            imgsz=imgsz,
            conf=conf_floor,
            device=self._device,
            max_det=max_det,
            verbose=False,
            save=False,
            augment=augment,
        )

        rows: list[dict] = []
        for result, (x0, y0) in zip(results, offsets):
            if result.boxes is None:
                continue
            xy = result.boxes.xyxy.detach().cpu().numpy()
            scores = result.boxes.conf.detach().cpu().numpy()
            classes = result.boxes.cls.detach().cpu().numpy().astype(int)
            polys = result.masks.xy if result.masks is not None else [None] * len(xy)
            for b, score, cls, poly in zip(xy, scores, classes, polys):
                if cls != 0:
                    continue
                shifted_poly = None
                if poly is not None and len(poly) >= 3:
                    shifted_poly = poly + np.array([x0, y0], dtype=np.float32)
                rows.append(
                    {
                        "bbox": [float(b[0] + x0), float(b[1] + y0), float(b[2] + x0), float(b[3] + y0)],
                        "confidence": float(score),
                        "polygon": shifted_poly,
                    }
                )

        kept = [r for r in _nms_rows(rows, nms_iou) if r["confidence"] >= conf_thr]

        vis = cv2.cvtColor(np.asarray(rgb_img), cv2.COLOR_RGB2BGR)
        overlay = vis.copy()
        findings: list[FindingIn] = []

        for idx, det in enumerate(kept, start=1):
            x1, y1, x2, y2 = det["bbox"]
            conf_pct = round(det["confidence"] * 100.0, 1)
            poly = det["polygon"]
            if poly is not None and len(poly) >= 3:
                pts = np.round(poly).astype(np.int32)
                cv2.fillPoly(overlay, [pts], (60, 60, 235))
                cv2.polylines(vis, [pts], True, (60, 60, 235), 2)
            cv2.rectangle(vis, (int(x1), int(y1)), (int(x2), int(y2)), (0, 210, 255), 2)
            cv2.putText(
                vis,
                f"Caries #{idx} {conf_pct:.0f}%",
                (int(x1), max(int(y1) - 6, 14)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (0, 210, 255),
                2,
                cv2.LINE_AA,
            )
            findings.append(
                FindingIn(
                    name="Dental Caries",
                    confidence=conf_pct,
                    description=(
                        f"Bitewing caries region #{idx} detected at bounding box "
                        f"({int(x1)}, {int(y1)})-({int(x2)}, {int(y2)}) px."
                    ),
                    status="Detected",
                )
            )

        annotated_bgr = cv2.addWeighted(overlay, 0.35, vis, 0.65, 0)
        if not findings:
            findings.append(
                FindingIn(
                    name="No Dental Caries Detected",
                    confidence=100.0,
                    description=(
                        "Bitewing tiled segmentation model found no caries regions "
                        "above the 17% confidence threshold."
                    ),
                    status="Normal",
                )
            )

        return findings, annotated_bgr

    def _run_panoramic(self, image_path: Path) -> tuple[list[FindingIn], np.ndarray]:
        model = self._get_panoramic()
        conf_thr = 0.30
        result = model.predict(
            source=str(image_path),
            imgsz=640,
            conf=conf_thr,
            iou=0.60,
            device=self._device,
            verbose=False,
            save=False,
        )[0]

        data = np.fromfile(str(image_path), dtype=np.uint8)
        raw_img = cv2.imdecode(data, cv2.IMREAD_COLOR)
        if raw_img is None:
            with Image.open(image_path) as im:
                raw_img = cv2.cvtColor(np.asarray(im.convert("RGB")), cv2.COLOR_RGB2BGR)
        h, w = raw_img.shape[:2]

        findings: list[FindingIn] = []
        if result.boxes is not None and len(result.boxes) > 0:
            boxes_px = result.boxes.xyxy.detach().cpu().numpy()
            boxes_norm = result.boxes.xyxyn.detach().cpu().numpy()
            scores = result.boxes.conf.detach().cpu().numpy()
            classes = result.boxes.cls.detach().cpu().numpy().astype(int)

            order = np.argsort(-scores)
            for idx_num, k in enumerate(order, start=1):
                cls_id = int(classes[k])
                cls_name = str(model.names.get(cls_id, f"Class {cls_id}"))
                conf_pct = round(float(scores[k]) * 100.0, 1)
                x1, y1, x2, y2 = [int(v) for v in boxes_px[k]]
                color = PANORAMIC_COLORS_BGR.get(cls_id, (0, 200, 255))

                cv2.rectangle(raw_img, (x1, y1), (x2, y2), color, 2)
                cv2.putText(
                    raw_img,
                    f"#{idx_num} {cls_name} {conf_pct:.0f}%",
                    (x1, max(y1 - 6, 14)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    color,
                    2,
                    cv2.LINE_AA,
                )

                lower_name = cls_name.lower()
                if "no target" in lower_name:
                    status_label = "Normal"
                    loc_text = "Full dental arch"
                elif "crown" in lower_name or "root canal" in lower_name:
                    status_label = "Previous Treatment"
                    loc_text = f"Quadrant {_approx_quadrant(boxes_norm[k].tolist())} (approx.)"
                else:
                    status_label = "Detected"
                    loc_text = f"Quadrant {_approx_quadrant(boxes_norm[k].tolist())} (approx.)"

                note = PANORAMIC_NOTES.get(lower_name, "Detected by panoramic dental model.")
                findings.append(
                    FindingIn(
                        name=cls_name,
                        confidence=conf_pct,
                        description=f"{note} Location: {loc_text}.",
                        status=status_label,
                    )
                )

        if not findings:
            findings.append(
                FindingIn(
                    name="No Target Findings",
                    confidence=100.0,
                    description=(
                        f"Panoramic detector ({w}x{h} px) found no target dental conditions "
                        "above the 30% confidence threshold."
                    ),
                    status="Normal",
                )
            )

        return findings, raw_img

    def _run_periapical(self, image_path: Path) -> tuple[list[FindingIn], np.ndarray]:
        seg = self._get_periapical()
        result = seg.predict(image_path)
        annotated_bgr = seg.render(result, image_path)

        findings: list[FindingIn] = []
        for det in result.get("detections", []):
            raw_cls = det["class_name"]
            pretty_name, status_label = PERIAPICAL_CLASS_LABELS.get(
                raw_cls, (raw_cls.replace("_", " "), "Detected")
            )
            conf_pct = round(float(det["confidence"]) * 100.0, 1)
            area_px = float(det.get("area_px", 0.0))
            area_pct = float(det.get("area_fraction", 0.0)) * 100.0
            src = det.get("source_model", "ensemble")
            findings.append(
                FindingIn(
                    name=pretty_name,
                    confidence=conf_pct,
                    description=(
                        f"Segmented by periapical model {src} "
                        f"(area: {area_px:.0f} px, {area_pct:.2f}% of radiograph)."
                    ),
                    status=status_label,
                )
            )

        if not findings:
            findings.append(
                FindingIn(
                    name="No Target Findings",
                    confidence=100.0,
                    description=(
                        "Periapical ensemble (E1 + E7) found no caries, periapical lesions, "
                        "or restorations above validated thresholds."
                    ),
                    status="Normal",
                )
            )

        return findings, annotated_bgr


registry = DentoraModelRegistry()
