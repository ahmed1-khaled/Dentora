# Dentora: Periapical X-ray Segmentation Model

An AI model that finds and outlines three findings on **periapical (IOPA) dental X-rays**:

**Dentora project team:** [Ahmed Khaled](https://github.com/ahmed1-khaled), **Abdelrahman**, and [Ahmed Mohsen](https://github.com/Ahmed-Mohsen-101).

**Executed experiment notebook:** [Dentora Periapical YOLO Segmentation](notebook/Dentora_Periapical_YOLO_Segmentation.ipynb) — includes dataset/leakage analysis, annotator agreement, preprocessing studies, model selection, held-out test metrics, and prediction galleries.

| id | class | what it is |
|---|---|---|
| 0 | **Caries** | tooth decay |
| 1 | **Lesion_Periapical** | infection or lesion at the root tip |
| 2 | **Restoration** | fillings, crowns, root-canal fillings |

> ⚠️ **Decision support only.** The model helps a dentist; it doesn't diagnose. Every API response includes a `disclaimer` field, and the app must show it.

**The model:** our best system runs **two networks together** and merges their findings. The first is E1 (YOLO11s-seg). The second is E7 (YOLOv8s-seg, which started from our teammate's panoramic-X-ray model). Both weight files are part of the one model, and both are required.

---

## 1. For the backend developer: what to focus on

**You only need 4 things from this folder:**

1. **`main.py`**: the ready FastAPI app. Run it, or copy its endpoints into the main Dentora backend.
2. **`dentora_periapical/`**: the inference code. Import it; **don't modify it**.
3. **`model/`**: the two weight files plus `model_card.json`. Keep the folder structure exactly as it is.
4. **`requirements.txt`**: the dependencies.

**You can ignore** the `notebook/` folder. It documents how the base model (E1) was trained and evaluated, and isn't used at runtime.

### ❗ Which weights file should the backend use? Both, through the `model/` folder
Don't pick a single `.pt` file. The model is **one system made of two weight files**, and the code loads both automatically:

```
model/
├── model_card.json      ← read first; it tells the code which files to load, the thresholds and the merge rule
├── weights/best.pt      ← network 1 (E1)
└── weights/best_e7.pt   ← network 2 (E7, started from the teammate's panoramic model)
```

* **Running `main.py` as is:** nothing to do. It loads both at startup.
* **Integrating into the main Dentora backend:** pass the **folder**, not a file:
  ```python
  from dentora_periapical import PeriapicalSegmenter
  seg = PeriapicalSegmenter("model")     # once, at server startup
  result = seg.predict(image)            # for every X-ray from the Periapical upload slot
  ```
* **Don't** load `best.pt` alone with `YOLO("best.pt")`. That skips the second network, the merge and the validated thresholds, and gives weaker results than the ones in this README.

### Where this fits in the Dentora app
Each X-ray type has its own upload slot in the frontend and its own model. This package is **only the Periapical model**:
```
Frontend upload slot      →  model
Panoramic                 →  teammate's panoramic model (separate)
Bitewing                  →  teammate's bitewing model (separate)
Periapical                →  this package  (POST /predict)
```
`best_e7.pt` here is a periapical model, even though it started from the panoramic model. The original panoramic model stays separate in the Panoramic slot. The two don't conflict, and this package's code is named `dentora_periapical`, so it won't clash with the other models' code.

### Quick start
```bash
pip install torch                       # CPU or CUDA build from https://pytorch.org
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
# GPU server:              set DENTORA_DEVICE=0  before starting
# model folder elsewhere:  set DENTORA_MODEL_DIR=/path/to/model
```

In your own code, create the model once with the **model folder**: `PeriapicalSegmenter("model")`. (An earlier version took a path to `best.pt` instead.)

### Endpoints
| method | path | send | get back |
|---|---|---|---|
| POST | `/predict` | form field `file` (JPG/PNG X-ray) | JSON with all findings and the per-X-ray summary |
| POST | `/predict?min_conf=0.3` | same | one threshold for all classes instead of the validated ones (higher = fewer false alarms, more misses) |
| POST | `/predict/overlay` | same | JPEG of the X-ray with the findings drawn on it |

```bash
curl -F "file=@xray.jpg" "${DENTORA_API_URL}/predict"
```

### Response format (`/predict`)
```json
{
  "image_size": [1171, 886],
  "model_version": "2.0.0",
  "models": ["E1", "E7"],
  "preprocessing": "gray",
  "thresholds": {"Caries": 0.125, "Lesion_Periapical": 0.25, "Restoration": 0.4},
  "detections": [
    {
      "class_id": 0,
      "class_name": "Caries",
      "confidence": 0.31,
      "bbox_xyxy": [271.6, 97.4, 344.4, 159.8],
      "polygon": [[x1, y1], [x2, y2], ...],
      "area_px": 2882.1,
      "area_fraction": 0.002778,
      "source_model": "E7"
    }
  ],
  "counts":  {"Caries": 1, "Lesion_Periapical": 0, "Restoration": 1},
  "summary": {
    "Caries":            {"suspected": true,  "count": 1, "max_confidence": 0.31},
    "Lesion_Periapical": {"suspected": false, "count": 0, "max_confidence": null},
    "Restoration":       {"suspected": true,  "count": 1, "max_confidence": 0.87}
  },
  "alerts": ["Caries suspected - please review"],
  "disclaimer": "Decision-support output only. ..."
}
```
* `polygon` and `bbox_xyxy` are **pixel coordinates in the original uploaded image**, so the frontend can draw them directly.
* `image_size` is `[width, height]`.
* **`alerts` is the main thing to show the dentist.** It is the per-X-ray "please review" message for caries and lesions, and the most reliable output of the model (see section 4). The polygons show *where* to look; treat them as hints.
* `source_model` says which of the two networks produced the detection. It's for debugging only; the frontend doesn't need it.
* An empty `detections` list means nothing was found above the thresholds.

### ✅ Rules: these matter for correct results
1. **Send the original X-ray file.** Don't resize, compress, convert to 8-bit or filter it; the code applies the exact training preprocessing itself. 16-bit PNGs are supported.
2. **Keep `model/` exactly as delivered:** `model_card.json`, `weights/best.pt` and `weights/best_e7.pt`. The card lists both weight files, the merge rule and the thresholds (Caries 0.125, Lesion 0.25, Restoration 0.40). If the card is missing, the app refuses to start.
3. **Keep `ultralytics==8.4.21`.** The weights were produced with this version.
4. **Load the model once at startup**, as `main.py` does, never per request.
5. **Always show the `disclaimer`** to the user.

### Performance
* About **100 ms per image** on an NVIDIA Quadro T2000 (4 GB) GPU, measured end to end (preprocessing + both networks + merge).
* About **0.45 s per image** on CPU. A GPU isn't required.
* Weights: `best.pt` = E1, YOLO11s-seg (20 MB); `best_e7.pt` = E7, YOLOv8s-seg (23 MB).

---

## 2. Folder contents

```
dentora_periapical/                (this folder)
├── main.py                        FastAPI inference service
├── requirements.txt               Python dependencies
├── README.md                      this file
├── dentora_periapical/            inference package
│   ├── __init__.py                exports PeriapicalSegmenter
│   ├── config.py                  class names, colours, NMS setting
│   ├── preprocess.py              X-ray preprocessing (identical to training)
│   └── inference.py               PeriapicalSegmenter: runs both networks, merges, predict() -> JSON, render() -> overlay
├── model/
│   ├── weights/best.pt            network 1: E1 (YOLO11s-seg)
│   ├── weights/best_e7.pt         network 2: E7 (YOLOv8s-seg, started from the teammate's panoramic model)
│   └── model_card.json            settings: both networks, merge rule, thresholds, test metrics, weight hashes
└── notebook/
    └── Dentora_Periapical_YOLO_Segmentation.ipynb   training & evaluation of E1 (executed, with outputs)
```

---

## 3. How the model was built

1. **Dataset audit.** The 916 image files turned out to contain only **666 unique X-rays**; many were the same X-ray labelled by different annotators. Duplicates were detected and always kept in the same split, so no test image leaks into training.
2. **Split:** train / validation / test = 464 / 100 / 102 unique X-rays.
3. **Preprocessing:** every image is converted to 8-bit grayscale (16-bit X-rays are rescaled robustly). The same code runs in training and in this API. Grayscale beat CLAHE contrast enhancement.
4. **Network 1 (E1):** YOLO11s-seg pretrained on COCO, fine-tuned at 640 px with X-ray-appropriate augmentation (flips, small rotations, brightness, mosaic).
5. **Network 2 (E7):** YOLOv8s-seg started from our teammate's Dentora panoramic model (YOLOv8s trained on the public MOPG-7 panoramic dataset). 94% of its parameters carried over; it was then trained for 80 epochs on our data. On its own it is weaker than E1, but it finds different things, so combining the two helps.
6. **Combining:** both networks run on each X-ray, and overlapping findings of the same class are merged (the more confident one wins).
7. **Thresholds:** chosen per class to favour recall (fewer missed findings).
8. **Fair selection:** 12 candidate systems were compared **on the validation set only**, using a rule written down in advance. The test set was used **once**, at the end. The code in this folder was checked to reproduce the test numbers exactly.
   * Other candidates included a mirror-image second pass, a caries-only zoomed-tile model and higher-resolution training. They were rejected for too many false alarms or no gain.

---

## 4. Results (held-out test set, 102 unique X-rays)

### Per X-ray: is the finding present on this X-ray?
| class | sensitivity (X-rays with the finding that get an alert) | specificity (X-rays without it that get no alert) |
|---|---|---|
| Caries | **0.83** | 0.61 |
| Lesion_Periapical | **0.81** | 0.63 |

### Per finding: is each spot found?
| class | recall | precision | F1 |
|---|---|---|---|
| Restoration | **0.90** | 0.84 | 0.87 |
| Lesion_Periapical | **0.64** | 0.64 | 0.64 |
| Caries | **0.66** | 0.32 | 0.43 |

"Found" means the predicted outline overlaps the expert's outline by at least 30% (IoU ≥ 0.3). With the stricter 50% overlap, recall is Caries 0.57, Lesion 0.57 and Restoration 0.88. All numbers are in `model/model_card.json` under `test_metrics`.

**How to read this:**
* **Restorations:** reliable.
* **Caries and lesions:** use the model as a **screening aid**. It raises a "please review" alert on more than 80% of X-rays that have caries or a lesion.
* **The cost is false alarms:** about 2 of 3 caries marks are false, and about 4 of 10 healthy X-rays get a caries alert. If that is too many in practice, send `min_conf` (for example 0.25) to trade recall for precision.
* **Context for caries:** two human annotators agreed on caries with an F1 score of only 0.66, so caries labels are uncertain even for experts.
* With only 102 test X-rays, each number can be off by about ±0.05–0.08.

---

### Saved held-out test outputs

These images are exported from the executed notebook's test-evaluation cells.

![Periapical test confusion matrix](../../../docs/results/periapical-test-confusion-matrix.png)

![Periapical test precision-recall curve](../../../docs/results/periapical-test-pr-curve.png)

![Periapical test reference annotations and model masks](../../../docs/results/periapical-test-gallery.png)

The gallery shows selected examples from the held-out test split and displays the dataset's internal sample IDs. The underlying Mendeley dataset is cited below; review its CC BY 4.0 terms and attribution requirements before reuse. These are qualitative illustrations and do not replace the aggregate test metrics in this README or model card.

## 5. Are these results good? Yes, compared with published work and with human experts

**Short answer:** these are **solid, satisfactory results** for this task. They sit at or above the level of comparable published work. The model is close to how well two human experts agree with each other on this dataset. In our literature and GitHub review, we found **no published result of 0.80+ for caries or periapical-lesion detection that was measured the way we measure** (outline-level, on a held-out test set with duplicates removed).

### 1. Our model is close to the human-agreement ceiling
Two expert annotators labelled the same X-rays in this dataset. Their agreement with each other is the realistic ceiling for any model trained on their labels:

| class | agreement between two human experts (F1) | our model |
|---|---|---|
| Caries | **0.66** | finds 66% of caries spots, and raises an alert on 83% of X-rays with caries |
| Lesion_Periapical | 0.82 | finds 64% of lesions, and raises an alert on 81% of X-rays with a lesion |
| Restoration | 0.91 | F1 0.87, recall 0.90 |

Some of the model's "errors" on caries are spots the experts themselves disagree about. Wider evidence agrees that caries is hard even for people:
* On bitewing X-rays, experienced dentists scored only F1 0.38–0.50 against an expert panel ([AI-Dentify, PMC10946166](https://pmc.ncbi.nlm.nih.gov/articles/PMC10946166)).
* A systematic review puts dentists' sensitivity for proximal caries on periapical X-rays at about 42% ([PMC9139265](https://pmc.ncbi.nlm.nih.gov/articles/PMC9139265/)).

### 2. Comparable published models score in the same range
| study | X-ray type | result |
|---|---|---|
| YOLOv8, 1,191 periapical X-rays, periapical disease ([Hirata/Panyarak](https://he01.tci-thaijo.org/index.php/bulletinAMS/article/view/285818)) | periapical | mAP50 0.59 (multi-class), 0.66 (healthy vs diseased) |
| AI-Dentify caries, lenient overlap (IoU 0.3) ([PMC10946166](https://pmc.ncbi.nlm.nih.gov/articles/PMC10946166)) | bitewing | mAP 0.63–0.65, F1 about 0.55 |
| DENTEX international challenge, winning team ([arXiv 2305.19112](https://arxiv.org/html/2305.19112v2)) | panoramic | AP50 0.60 |
| YOLOv8 periapical lesions in DENTEX ([PMC10968763](https://pmc.ncbi.nlm.nih.gov/articles/PMC10968763)) | panoramic | lesion F1 0.57 |
| Early caries, YOLO series ([PMC10584768](https://pmc.ncbi.nlm.nih.gov/articles/PMC10584768)) | bitewing | recall 0.23 for the earliest lesions; mAP50 0.52–0.61 |
| **Our model** (outline-level, duplicate-free test set) | **periapical** | **caries recall 0.66, lesion recall 0.64, restoration recall 0.90** |

The metrics in this table are not identical, so it shows the range, not an exact ranking. The pattern is still clear: on honest detection metrics, the field sits at about **0.55–0.66** for caries and periapical lesions, and our model is at the top of that range.

### 3. Why some papers report 80–90%, and why those numbers aren't comparable
The high numbers we found all measure an **easier task** than ours:
* **Pre-cropped single teeth**, where the model only answers yes/no and never has to find the lesion. Lin 2022 reported caries F1 0.84 this way; on the same data, the detection-style approach scored only F1 0.29 ([PMC9139265](https://pmc.ncbi.nlm.nih.gov/articles/PMC9139265/)).
* **Boxes or pixel overlap instead of outlines**, for example a pixel Dice of 0.89 in PRAD-10K ([arXiv 2504.07760](https://arxiv.org/html/2504.07760v1)).
* **Very small test sets**, for example about 41 caries and 26 lesions in Ari 2022 ([PMC9777016](https://pmc.ncbi.nlm.nih.gov/articles/PMC9777016)), or 85 test images ([PMC12537981](https://pmc.ncbi.nlm.nih.gov/articles/PMC12537981/)).
* **Random splits with no duplicate check.** None of the high-scoring periapical papers we reviewed describes removing duplicates or splitting by patient. In our dataset, 916 files are only 666 unique X-rays. A random split would put copies of the same X-ray in both training and test, which inflates the score. We prevented that.

### 4. What makes this work stand out
* **First honest baseline on this dataset:** at the time of our review, no results had been published on this Mendeley dataset, and none with a duplicate-aware split.
* **Fair evaluation:** the test set was used **once**, after everything was chosen on validation.
* **Strong screening results:** an alert on **83%** of X-rays with caries and **81%** with lesions, and **90%** of restorations found.

**Honest limits to mention alongside this:**
* The model raises many caries false alarms (precision 0.32; 39% of healthy X-rays get a caries alert).
* The test set is small (102 X-rays, about ±0.05–0.08).
* It hasn't been tested on other clinics' X-ray machines yet.

---

## 6. Data

**Training dataset:** *Intraoral Radiographic Database for Periapical Lesions, Restorations, and Tooth Decay Detection* (Mendeley Data)
🔗 https://data.mendeley.com/datasets/znby8r7bvc/1
* 916 periapical X-rays with polygon (instance segmentation) labels, YOLO format, 3 classes.
* Check the licence on the dataset page before any commercial use.

**Teammate's pre-trained model (start point for E7):** Dentora panoramic model, YOLOv8s detection, trained on the MOPG-7 panoramic X-ray dataset (https://data.mendeley.com/datasets/24wytrvtcz/1).

---

## 7. Known limitations
* Trained on a single public dataset of 666 unique X-rays. Accuracy on other clinics' X-ray sensors hasn't been tested yet.
* Tuned for recall: expect many caries false alarms (see section 4).
* Labels for small caries are unreliable, even between human experts.
* Very small or heavily compressed uploads will perform worse; the training X-rays are 1171×886 or 1300×1800 px (shorter side never under ~880 px).
* No clinical validation has been done. Outputs must be reviewed by a dentist.
