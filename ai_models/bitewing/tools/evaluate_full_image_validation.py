from __future__ import annotations
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
from ultralytics import YOLO


def box_area(b):
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def iou(a, b):
    x1 = max(a[0], b[0])
    y1 = max(a[1], b[1])
    x2 = min(a[2], b[2])
    y2 = min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    union = box_area(a) + box_area(b) - inter
    return inter / union if union > 0 else 0.0


def center(b):
    return ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)


def inside(p, b):
    return b[0] <= p[0] <= b[2] and b[1] <= p[1] <= b[3]


def corresponds(a, b):
    return inside(center(a), b) or inside(center(b), a)


def nms(rows, threshold):
    rows = sorted(rows, key=lambda x: x["confidence"], reverse=True)
    kept = []
    for row in rows:
        if all(iou(row["bbox"], other["bbox"]) < threshold for other in kept):
            kept.append(row)
    return kept


def greedy_counts(preds, gts, conf):
    tp = fp = fn = 0
    for image_id, boxes in gts.items():
        p = [x["bbox"] for x in preds.get(image_id, []) if x["confidence"] >= conf]
        g = [list(x) for x in boxes]
        while p and g:
            all_boxes = [("p", b) for b in p] + [("g", b) for b in g]
            side, largest = max(all_boxes, key=lambda z: box_area(z[1]))
            if side == "p":
                opts = [
                    (intersection, box_area(b), i, b)
                    for i, b in enumerate(g)
                    if corresponds(largest, b)
                    for intersection in [
                        max(0, min(largest[2], b[2]) - max(largest[0], b[0]))
                        * max(0, min(largest[3], b[3]) - max(largest[1], b[1]))
                    ]
                ]
                if not opts:
                    p.remove(largest)
                    fp += 1
                    continue
                _, _, idx, _ = max(opts, key=lambda z: (z[0], z[1]))
                p.remove(largest)
                g.pop(idx)
                tp += 1
            else:
                opts = [
                    (
                        max(0, min(b[2], largest[2]) - max(b[0], largest[0]))
                        * max(0, min(b[3], largest[3]) - max(b[1], largest[1])),
                        box_area(b), i, b,
                    )
                    for i, b in enumerate(p)
                    if corresponds(b, largest)
                ]
                if not opts:
                    g.remove(largest)
                    fn += 1
                    continue
                _, _, idx, _ = max(opts, key=lambda z: (z[0], z[1]))
                g.remove(largest)
                p.pop(idx)
                tp += 1
        fp += len(p)
        fn += len(g)

    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": precision, "recall": recall, "f1": f1}


def axis_positions(length: int, tile_length: int, grid: int):
    max_start = max(0, length - tile_length)
    if grid == 1:
        return [0]
    return sorted({int(round(i * max_start / (grid - 1))) for i in range(grid)})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", type=Path, required=True)
    ap.add_argument("--images", type=Path, default=Path("data/processed/roboflow_v1_segmentation/images/val"))
    ap.add_argument("--labels", type=Path, default=Path("data/processed/roboflow_v1_segmentation/labels/val"))
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--tile-fraction", type=float, default=0.60)
    ap.add_argument("--grid", type=int, default=2, help="Number of evenly spaced tile positions on each axis.")
    ap.add_argument("--nms-iou", type=float, default=0.50)
    ap.add_argument("--device", default="0")
    ap.add_argument("--conf-floor", type=float, default=0.001)
    ap.add_argument("--augment", action="store_true", help="Enable Ultralytics test-time augmentation.")
    a = ap.parse_args()

    if not 0.10 <= a.tile_fraction <= 1.0:
        raise SystemExit("--tile-fraction must be between 0.10 and 1.0")
    if not 1 <= a.grid <= 5:
        raise SystemExit("--grid must be between 1 and 5")
    if a.imgsz < 320:
        raise SystemExit("--imgsz must be at least 320")

    model = YOLO(str(a.model))
    gts = {}
    preds = {}
    images = sorted(a.images.glob("*.jpg"))
    if len(images) != 110:
        raise SystemExit(f"Expected 110 validation images, found {len(images)}")

    for idx, image_path in enumerate(images, 1):
        with Image.open(image_path) as im:
            image = im.convert("RGB")
        w, h = image.size
        label_path = a.labels / (image_path.stem + ".txt")
        gt = []
        if label_path.is_file():
            for line in label_path.read_text(encoding="utf-8").splitlines():
                parts = line.split()
                if len(parts) < 7 or int(parts[0]) != 0:
                    continue
                xy = np.asarray(list(map(float, parts[1:])), dtype=float).reshape(-1, 2)
                x1 = float(xy[:, 0].min() * w)
                y1 = float(xy[:, 1].min() * h)
                x2 = float(xy[:, 0].max() * w)
                y2 = float(xy[:, 1].max() * h)
                if x2 > x1 and y2 > y1:
                    gt.append([x1, y1, x2, y2])
        gts[image_path.name] = gt

        tw = max(2, int(round(w * a.tile_fraction)))
        th = max(2, int(round(h * a.tile_fraction)))
        x_starts = axis_positions(w, tw, a.grid)
        y_starts = axis_positions(h, th, a.grid)
        rows = []
        for y0 in y_starts:
            for x0 in x_starts:
                tile = image.crop((x0, y0, x0 + tw, y0 + th))
                result = model.predict(
                    source=np.asarray(tile), imgsz=a.imgsz, conf=a.conf_floor,
                    device=a.device, max_det=200, verbose=False, save=False,
                    augment=a.augment,
                )[0]
                if result.boxes is None:
                    continue
                xy = result.boxes.xyxy.detach().cpu().numpy()
                scores = result.boxes.conf.detach().cpu().numpy()
                classes = result.boxes.cls.detach().cpu().numpy().astype(int)
                for b, score, cls in zip(xy, scores, classes):
                    if cls != 0:
                        continue
                    rows.append({
                        "bbox": [
                            float(b[0] + x0), float(b[1] + y0),
                            float(b[2] + x0), float(b[3] + y0),
                        ],
                        "confidence": float(score),
                        "tile_x": x0, "tile_y": y0,
                    })
        preds[image_path.name] = nms(rows, a.nms_iou)
        if idx % 10 == 0 or idx == len(images):
            print(
                f"Processed {idx}/{len(images)} images | "
                f"tiles/image={len(x_starts) * len(y_starts)} | "
                f"grid={a.grid}x{a.grid} | augment={a.augment}",
                flush=True,
            )

    thresholds = [round(float(t), 2) for t in np.arange(0.10, 0.251, 0.01)]
    metrics = {str(t): greedy_counts(preds, gts, t) for t in thresholds}
    gt_total = sum(len(v) for v in gts.values())
    if gt_total != 492:
        raise AssertionError(f"Expected 492 ground-truth boxes, found {gt_total}")

    for threshold in thresholds:
        item = metrics[str(threshold)]
        pred_total = sum(
            1 for rows in preds.values() for prediction in rows
            if prediction["confidence"] >= threshold
        )
        item["ground_truth_total"] = gt_total
        item["predictions_at_confidence"] = pred_total
        if item["tp"] + item["fn"] != gt_total:
            raise AssertionError(
                f"Metric accounting error at conf={threshold}: "
                f"TP+FN={item['tp'] + item['fn']} but GT={gt_total}"
            )
        if item["tp"] + item["fp"] != pred_total:
            raise AssertionError(
                f"Metric accounting error at conf={threshold}: "
                f"TP+FP={item['tp'] + item['fp']} but predictions={pred_total}"
            )

    best = max(thresholds, key=lambda t: metrics[str(t)]["f1"])
    output = {
        "model": str(a.model.resolve()),
        "images": len(images),
        "imgsz": a.imgsz,
        "tile_fraction": a.tile_fraction,
        "grid": a.grid,
        "tiles_per_image": a.grid * a.grid,
        "augment": bool(a.augment),
        "nms_iou": a.nms_iou,
        "ground_truth_boxes": gt_total,
        "predictions_before_confidence_filter": sum(len(v) for v in preds.values()),
        "confidence_metrics": metrics,
        "best_validation_f1_threshold": best,
        "selection_note": "Threshold chosen on Roboflow validation only; do not tune against D1.",
        "matching": "Centroid-in-box greedy matching with complete FP/FN accounting on original full images.",
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps(output, indent=2), flush=True)


if __name__ == "__main__":
    main()
