# DENTORA BITEWING — BEST MODEL HANDOFF
**Release date:** 9 December 2026

**فريق Dentora:** [Ahmed Khaled](https://github.com/ahmed1-khaled)، **Abdelrahman**، و[Ahmed Mohsen](https://github.com/Ahmed-Mohsen-101)

## ابدأ من هنا
- ملف الموديل الأساسي موجود مباشرة في جذر المجلد باسم **`best.pt`**.
- بعد فك ضغط الحزمة، المسار هو: `DENTORA_BITEWING_BEST_MODEL_2026-12-09/best.pt`.
- عند إضافته إلى مشروع Dentora، انسخه إلى المسار الذي يقرأه التطبيق. المسار التجريبي المقترح داخل المشروع هو `models/experimental/caries_auto_optimized/best.pt`.

## معلومات الموديل
- **Task:** YOLO segmentation checkpoint.
- **Classes:** Caries only (`class 0 = caries`). هذا ليس موديل الإنتاج ثنائي الفئة (caries + enamel).
- **File size:** approximately 6.45 MB.
- **SHA-256:** `69152339B4D04905B61BCE0BF7A3007D45A5CA448F414940CEC385D4F8307D12`.

## أفضل نتيجة موثقة
| Metric | Result |
|---|---:|
| Precision | **76.86%** |
| Recall | **81.71%** |
| F1 | **79.21%** |
| TP / FP / FN | 402 / 121 / 90 |
| Validation images | 110 |
| Ground-truth caries boxes | 492 |

هذه النتيجة هي Detection F1 على مجموعة تطوير/Validation من Roboflow وليست Clinical Accuracy ولا اختبارًا مستقلاً خارجيًا. تقرير التفاصيل موجود في `evaluation/validation_report.json`.

## إعدادات الـInference المرتبطة بالنتيجة
- Input size: `640`.
- Split each original image into `2 × 2` overlapping tiles.
- Tile fraction: `0.60` من عرض وارتفاع الصورة لكل tile.
- Merge tile detections back to original-image coordinates.
- Cross-tile/global NMS IoU: `0.02`.
- Confidence threshold: `0.17`.
- Per-tile inference confidence floor: `0.001`; `max_det=200`; augmentation disabled.

**مهم:** قيمة NMS `0.02` هنا تخص الـglobal NMS بعد دمج نتائج الـtiles. لا تخلط بينها وبين قيمة NMS الداخلية في Ultralytics لكل tile. تغيير الـpipeline أو استخدام `model.predict()` على الصورة كاملة مباشرة لن يعيد نفس نتيجة 79.21%.

## تحميل سريع للموديل في Python
```python
from ultralytics import YOLO

model = YOLO('best.pt')
results = model.predict('path/to/bitewing.jpg', imgsz=640, conf=0.17, save=True)
```

هذا مثال smoke test لصورة واحدة فقط، وليس تنفيذًا لبروتوكول الـ2×2 tiles الذي أنتج نتيجة الـValidation أعلاه.

## إعادة تقييم الـValidation
الحزمة تحتوي على `tools/evaluate_full_image_validation.py` وعلى `RUN_VALIDATION.cmd`. يلزم توفير نفس صور الـValidation الأصلية (110 JPG) وملفات YOLO segmentation labels المقابلة (492 caries boxes)؛ البيانات نفسها غير مرفقة.

من CMD:
```cmd
RUN_VALIDATION.cmd "D:\path\to\images\val" "D:\path\to\labels\val"
```

أو شغّل أداة التقييم مباشرة:
```cmd
python tools\evaluate_full_image_validation.py --model best.pt --images "D:\path\to\images\val" --labels "D:\path\to\labels\val" --out evaluation\reproduced_validation.json --imgsz 640 --tile-fraction 0.60 --grid 2 --nms-iou 0.02 --device 0 --conf-floor 0.001
```

للتشغيل على CPU استخدم `--device cpu` بدل `--device 0`. يتوقع evaluator وجود 110 ملفات JPG و492 ground-truth caries boxes.

## التبعيات
```cmd
python -m pip install -r requirements.txt
```

## تنبيه دمج مهم
لا تستبدل `models/final/best.pt` الخاص بالإنتاج بهذا الملف قبل مراجعة التكامل؛ موديل التسليم هنا **Caries-only**، بينما موديل الإنتاج الأصلي ثنائي الفئة ويتوقع Caries وEnamel. يلزم تحديث الكود الذي يقرأ أسماء الفئات والمخرجات قبل أي استبدال.

هذا النموذج Research / Decision-Support prototype فقط. كل نتيجة مشتبه بها تحتاج مراجعة طبيب أسنان، ولا يُستخدم لاتخاذ تشخيص مستقل.

## Notebook التقييم ومقارنة V3 وV5

- [Bitewing validation-analysis notebook](https://github.com/ahmed1-khaled/dentora-bitewing/blob/main/notebooks/bitewing-validation-analysis.ipynb) — يعيد رسم المقارنة من ملف JSON المحفوظ، ولا يعيد تدريب الأوزان.
- [V3/V5 threshold comparison chart](https://raw.githubusercontent.com/ahmed1-khaled/dentora-bitewing/main/assets/bitewing-threshold-comparison.svg)
- [Full-image validation evaluator](https://github.com/ahmed1-khaled/Dentora/blob/main/ai_models/bitewing/tools/evaluate_full_image_validation.py)
