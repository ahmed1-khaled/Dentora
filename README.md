# Dentora

[![Dentora CI](https://github.com/ahmed1-khaled/Dentora/actions/workflows/ci.yml/badge.svg)](https://github.com/ahmed1-khaled/Dentora/actions/workflows/ci.yml)

**A dental X-ray analysis and case-management platform with three modality-specific computer-vision pipelines.**

Dentora brings clinician accounts, patient records, dental-radiograph uploads, AI-assisted findings, annotated image review, and report management into one web application.

![Dentora system architecture](docs/images/dentora-system-overview.svg)

**Project contributors:** Dentora is a collaborative project by [Ahmed Khaled](https://github.com/ahmed1-khaled), **Abdelrahman**, and [Ahmed Mohsen](https://github.com/Ahmed-Mohsen-101).

**AI model authorship:** Research, training, evaluation, and checkpoint ownership for Dentora's AI models are credited solely to [Ahmed Khaled](https://github.com/ahmed1-khaled). Project-level contributor credit is separate from model authorship.

**Contributor details:** [CONTRIBUTORS.md](CONTRIBUTORS.md).

> [!IMPORTANT]
> Dentora is a research and decision-support prototype, not a medical device. Its output is not a diagnosis and must not be used alone for screening, treatment planning, or clinical decisions. Every finding and image must be reviewed by a qualified dental professional.

---

## Table of contents

- [What Dentora does](#what-dentora-does)
- [Application workflow](#application-workflow)
- [System architecture](#system-architecture)
- [AI model pipelines](#ai-model-pipelines)
- [Model notebooks and visual results](#model-notebooks-and-visual-results)
- [Technology stack](#technology-stack)
- [Repository layout](#repository-layout)
- [Getting started](#getting-started)
- [Configuration](#configuration)
- [Running the application](#running-the-application)
- [API surface](#api-surface)
- [Testing and CI](#testing-and-ci)
- [Security and data handling](#security-and-data-handling)
- [Known limitations](#known-limitations)
- [Related model repository](#related-model-repository)
- [Dataset references and reuse](#dataset-references-and-reuse)
- [Contributing](#contributing)
- [License and project credits](#license-and-project-credits)

## What Dentora does

Dentora is designed around a clinician's review workflow rather than a standalone model demo.

| Area | What it provides |
|---|---|
| Clinician accounts | Registration, sign-in, profile editing, and password changes |
| Patient management | Create, search, update, view, and delete clinician-owned patient records |
| Radiograph intake | Upload PNG/JPEG files and select the corresponding imaging modality |
| AI analysis | Dispatches each image to the Panoramic, Periapical, or Bitewing pipeline |
| Result review | Shows the original and annotated radiograph, candidate findings, status, and confidence scores |
| Clinical notes | Saves clinician notes against the generated report |
| Reports | Searchable report history and downloadable HTML report output |
| Dashboard | Patient, upload, analysis, report, and recent-activity summaries |

The application accepts a radiograph together with a patient record and imaging type. The backend stores the original image, creates an analysis record, runs the selected pipeline in a background task, saves the returned findings, and creates a report record.

## Application workflow

1. A clinician creates an account or signs in.
2. The clinician creates a patient record or selects an existing patient.
3. The clinician selects **Panoramic**, **Periapical**, or **Bitewing**.
4. A PNG or JPEG radiograph is uploaded. The backend validates the image and enforces the configured upload-size limit.
5. The X-ray record is created with a `pending` status.
6. The model registry selects the modality-specific pipeline. Analysis runs as a FastAPI background task.
7. Findings, confidence scores, processing status, and an annotated preview are saved.
8. The clinician reviews the output, adds notes, and downloads the report.

An analysis record can be `pending`, `completed`, or `failed`. A completed analysis creates one report record for its X-ray.

## System architecture

The application is split into a React client, a FastAPI application, a relational data layer, image-file storage, and a model registry.

~~~mermaid
flowchart TB
    Clinician[Clinician] --> UI[React + TypeScript]
    UI <-->|Authenticated REST requests| API[FastAPI]
    API --> Auth[JWT authentication and access checks]
    API --> Patients[Patient and X-ray services]
    API --> Reports[Reports and dashboard services]
    Patients <--> DB[(SQLAlchemy database)]
    Reports <--> DB
    Patients <--> Files[(Private image storage)]
    AI[AI model registry] --> Pan[Panoramic detector]
    AI --> Per[Periapical E1 + E7 ensemble]
    AI --> Bite[Bitewing tiled segmenter]
    API --> AI
    AI --> Files
    API --> Reports
~~~

### Backend responsibilities

- **Routers** implement authentication, doctor profiles, patients, X-rays, reports, and dashboard operations.
- **Dependencies** resolve the current clinician from a bearer token and provide database sessions.
- **Services** validate/store radiographs, call the configured AI mode, persist findings, and create reports.
- **Model registry** lazily loads and reuses the three local model pipelines. Model loading and inference are protected by locks.
- **SQLAlchemy models** connect doctors, patients, X-rays, findings, and reports.

### Data model

| Entity | Purpose | Main relationship |
|---|---|---|
| Doctor | Clinician account and profile | Owns patients, X-rays, and reports |
| Patient | Patient demographics | Belongs to a doctor; can have multiple X-rays |
| X-ray | Modality, source image, status, and timestamp | Belongs to a patient; has findings and one optional report |
| Finding | Model-generated label, confidence, description, and status | Belongs to one X-ray |
| Report | Report status, clinician notes, and timestamp | Belongs to a doctor and a unique X-ray |

Original and annotated images are stored as files; the database stores file references and metadata. Patient and X-ray access is filtered by the authenticated clinician.

## AI model pipelines

Each modality is handled by a separate model because the image field of view, labels, and computer-vision task differ.

| Modality | Model task | Model / pipeline | Main output |
|---|---|---|---|
| Panoramic | Object detection | YOLOv8s, seven target classes | Bounding boxes, class labels, confidence scores, approximate quadrant |
| Periapical | Instance segmentation | E1 YOLO11s-seg + E7 YOLOv8s-seg ensemble | Per-class masks, polygons, boxes, confidence, per-X-ray summary |
| Bitewing | Caries instance segmentation | YOLO segmentation with 2 × 2 overlapping tiles and global NMS | Candidate caries regions and annotated preview |

### Panoramic

The panoramic detector is trained on the MOPG-7 panoramic radiograph dataset.

**Target classes**

- Missing Teeth
- Dental Crown
- Root Canal
- Caries
- Broken Down Teeth
- Wisdom Teeth
- No Target Findings

**Documented experiment**

| Item | Value |
|---|---:|
| Images | 1,941 |
| Labelled boxes | 9,623 |
| Split | 1,551 train / 192 validation / 198 test |
| Inference image size | 640 |
| Confidence threshold in the application | 0.30 |
| NMS IoU in the application | 0.60 |

| Reported test metric | Result |
|---|---:|
| Precision | 0.671 |
| Recall | 0.713 |
| mAP50 | 0.684 |
| mAP50–95 | 0.288 |

The displayed quadrant is approximate image-region localisation. It is not validated FDI tooth numbering or per-tooth localisation.

### Periapical

The Periapical pipeline uses a two-model ensemble. Both checkpoints are required; loading only one checkpoint does not reproduce the documented system.

- **E1:** YOLO11s-seg, initialized from COCO-pretrained weights.
- **E7:** YOLOv8s-seg, initialized from Ahmed Khaled's Dentora panoramic detector and fine-tuned for the Periapical task.
- **Preprocessing:** grayscale conversion, including robust scaling for 16-bit images.
- **Input size:** 640.
- **Classes:** Caries, Periapical Lesion, Restoration.
- **Merge:** per-class mask NMS.
- **Confidence thresholds:** Caries 0.125, Periapical Lesion 0.25, Restoration 0.40.

The source data contained 916 files representing 666 unique radiographs. The unique-image split recorded in the model card is 464 train / 100 validation / 102 test.

**Reported held-out test results**

Metrics below use instance-mask overlap thresholds. The IoU threshold must be considered when comparing these numbers.

| Class | Precision @ IoU 0.30 | Recall @ IoU 0.30 | F1 @ IoU 0.30 |
|---|---:|---:|---:|
| Caries | 0.322 | 0.661 | 0.433 |
| Periapical Lesion | 0.635 | 0.635 | 0.635 |
| Restoration | 0.844 | 0.896 | 0.870 |

At IoU 0.50, the reported F1 values are 0.374 for Caries, 0.571 for Periapical Lesion, and 0.856 for Restoration. The model is tuned toward recall and produces a substantial number of false-positive caries marks. The score is not a calibrated probability.

Implementation: [Periapical inference package](ai_models/periapical/dentora_periapical/dentora_periapical/inference.py) · [Model card](ai_models/periapical/dentora_periapical/model/model_card.json).

### Bitewing

The Bitewing pipeline is a one-class caries segmenter. The application uses the following inference protocol:

1. Generate four overlapping tiles from the source radiograph using a 2 × 2 grid and a tile fraction of 0.60.
2. Run the segmentation model on each tile at 640-pixel input size.
3. Map detections back to original-image coordinates.
4. Apply global cross-tile NMS at IoU 0.02.
5. Keep candidate regions at or above confidence 0.17 and render the annotated preview.

**Reported development-validation result**

| Item | Result |
|---|---:|
| Validation images | 110 |
| Ground-truth caries boxes | 492 |
| Precision | 0.7686 |
| Recall | 0.8171 |
| Detection F1 | 0.7921 |
| TP / FP / FN | 402 / 121 / 90 |

This is a box-level full-image detection evaluation using centroid-in-box matching, not a mask-IoU segmentation score. The confidence threshold was selected on this same validation set. It is not an independent test or a clinical-accuracy estimate.

Implementation: [Bitewing pipeline in the model registry](backend/app/services/ai_models.py) · [Inference configuration](ai_models/bitewing/inference_config.json).

## Model notebooks and visual results

The project notebooks preserve the data exploration, training experiments, model selection, and evaluation work. The images below are exported from saved notebook outputs; they are not stock illustrations.

| Modality | Notebook | What it contains |
|---|---|---|
| Panoramic | [MOPG-7 detection notebook](ai_models/panoramic/Dentora%20Panoramic%20Model/Dentora_MOPG7_v3.ipynb) | Dataset audit, exploratory analysis, augmentation and imbalance experiments, YOLOv8 detection training, test evaluation, confusion matrix, PR curve, and prediction examples |
| Periapical | [Periapical segmentation notebook](ai_models/periapical/dentora_periapical/notebook/Dentora_Periapical_YOLO_Segmentation.ipynb) | Duplicate/leakage analysis, annotator agreement, preprocessing experiments, E1/E7 ensemble selection, held-out test evaluation, error analysis, and mask galleries |
| Bitewing | [Bitewing V3/V5 validation-analysis notebook](https://github.com/ahmed1-khaled/dentora-bitewing/blob/main/notebooks/bitewing-validation-analysis.ipynb) | The original training notebook is not currently tracked in the application repository. The model repository provides a report-analysis notebook and the full-image evaluation script. |

### Panoramic — held-out test results

The following saved outputs come from the final YOLOv8s detector evaluated on the notebook's test split.

![Panoramic test metrics](docs/results/panoramic-test-metrics.png)

![Panoramic confusion matrix and precision-recall curve](docs/results/panoramic-test-confusion-pr.png)

**Ground truth vs model predictions on test radiographs**

![Panoramic held-out test prediction examples](docs/results/panoramic-test-predictions.png)

The reported test metrics are precision **0.671**, recall **0.713**, mAP50 **0.684**, and mAP50–95 **0.288**. The test images are from the cited MOPG-7 dataset; the dataset is identified in the dataset references below.

### Periapical — held-out test results

These saved figures are from the final E1 + E7 segmentation ensemble on the held-out Periapical test split (102 unique radiographs / 137 annotation sets).

![Periapical test confusion matrix](docs/results/periapical-test-confusion-matrix.png)

![Periapical test precision-recall curve](docs/results/periapical-test-pr-curve.png)

**Reference annotations vs ensemble segmentation output**

![Periapical test segmentation gallery](docs/results/periapical-test-gallery.png)

At IoU 0.50, the notebook reports AP50 values of **0.305** for Caries, **0.535** for Periapical Lesion, and **0.876** for Restoration (mAP50 **0.572** across the classes). These are held-out test metrics from the cited Periapical dataset and use a different evaluation definition from the IoU 0.30 instance-F1 table above. The gallery shows selected examples from the public test split with the dataset's sample IDs; it is a qualitative visualisation, not a substitute for aggregate test metrics. See the Mendeley dataset reference and licence before reuse.

### Bitewing — validation comparison

![Bitewing V3 and V5 validation threshold comparison](https://raw.githubusercontent.com/ahmed1-khaled/dentora-bitewing/main/assets/bitewing-threshold-comparison.svg)

The chart is derived from the committed V3/V5 full-image validation JSON. It is a development-validation comparison, not an independent clinical test.

## Technology stack

| Layer | Technologies |
|---|---|
| Frontend | React 19, TypeScript, Vite, React Router, Lucide React |
| Backend | Python, FastAPI, Uvicorn, Pydantic, Pydantic Settings |
| Data access | SQLAlchemy 2 |
| Default database | SQLite; the application accepts a configurable SQLAlchemy database URL |
| Authentication | JWT bearer tokens, bcrypt password hashing |
| Image handling | Pillow, OpenCV, NumPy |
| Computer vision | PyTorch, Ultralytics YOLO, custom Periapical segmentation package |
| Backend tests | pytest, FastAPI TestClient |
| Frontend checks | ESLint, TypeScript build, Vite production build |

## Repository layout

~~~text
Dentora/
├── ai_models/
│   ├── panoramic/
│   │   └── Dentora Panoramic Model/
│   │       ├── dentora_best.pt
│   │       └── Dentora_MOPG7_v3.ipynb
│   ├── periapical/
│   │   └── dentora_periapical/
│   │       ├── dentora_periapical/
│   │       ├── model/
│   │       ├── notebook/
│   │       └── requirements.txt
│   └── bitewing/
│       ├── best.pt
│       ├── inference_config.json
│       └── tools/
├── backend/
│   ├── app/
│   │   ├── routers/
│   │   ├── services/
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   └── security.py
│   ├── tests/
│   ├── .env.example
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/
│   │   └── utils/
│   └── package.json
├── documentation/
└── docs/images/
~~~

## Detailed developer documentation

- [Backend guide](backend/README.md) — API modules, runtime modes, configuration, data model, security, and backend tests.
- [Frontend guide](frontend/README.md) — React pages, authentication flow, API client, upload/review behaviour, and frontend checks.
- [Technical documentation](documentation/README.md) — system architecture, data-flow diagrams, database design, modality evaluation, and project scope.

## Getting started

### Prerequisites

- Python 3.11 or a compatible newer Python release for the backend.
- Node.js 22 or a compatible current LTS release for the frontend.
- Git.
- For local AI inference: a compatible PyTorch installation, the model dependencies, and the model weights included in this repository.
- GPU acceleration is optional; the model registry can select CPU when no CUDA device is available.

### 1. Clone the repository

```bash
git clone https://github.com/ahmed1-khaled/Dentora.git
cd Dentora
```

### 2. Set up the backend

```bash
cd backend
python -m venv .venv
```

Activate the environment:

**Windows PowerShell**
```powershell
.\.venv\Scripts\Activate.ps1
```

**Linux / macOS**
```bash
source .venv/bin/activate
```

Install the backend/API dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Create the local environment file:

**Windows**
```powershell
Copy-Item .env.example .env
```

**Linux / macOS**
```bash
cp .env.example .env
```

Generate a unique secret key:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Set the generated value as `SECRET_KEY` in the local environment file. Do not use the example placeholder for a real deployment.

### 3. Set up the frontend

Open a second terminal from the repository root:

```bash
cd frontend
npm ci
```

## Configuration

The backend reads settings from environment variables and the local backend environment file.

| Variable | Purpose | Default / guidance |
|---|---|---|
| `SECRET_KEY` | Signs JWT access tokens | Replace the example value with a unique random secret |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access-token lifetime | 1440 minutes |
| `DATABASE_URL` | SQLAlchemy database connection | SQLite database in the backend workspace |
| `UPLOAD_DIR` | Original and annotated image storage | Backend uploads directory |
| `MAX_UPLOAD_MB` | Maximum accepted image size | 15 MB |
| `CORS_ORIGINS` | Allowed browser origins | Set to the exact frontend origin(s) used by your environment |
| `USE_MOCK_AI` | Enables deterministic mock results | `true` in the example configuration |
| `PRELOAD_MODELS` | Loads available local models during startup | `true` |
| `AI_DEVICE` | Inference device selection | `auto`, `cpu`, or a supported device identifier |
| `AI_MODELS_DIR` | Location of the modality model folders | Defaults to the repository's `ai_models/` directory |
| `AI_SERVICE_URL` | Optional external AI service | Leave unset to use local or mock inference |
| `AI_SERVICE_KEY` | Optional shared key for an external AI service | Configure only when using the external service integration |

### Mock mode versus real inference

The example configuration uses `USE_MOCK_AI=true`. In this mode, the application exercises the upload, persistence, report, and review workflow with deterministic demonstration findings. These findings are not model predictions.

To run the integrated local models:

1. Install a PyTorch build suitable for your operating system and hardware.
2. Install the relevant OpenCV and Ultralytics dependencies.
3. Set `USE_MOCK_AI=false`.
4. Keep the repository's `ai_models/` directory structure intact, or set `AI_MODELS_DIR` to the directory containing the three modality folders.
5. Set `AI_DEVICE=auto` to allow CUDA detection, or explicitly choose CPU / a supported accelerator.

**Dependency compatibility note:** the Periapical model card records Ultralytics 8.4.21, while the Bitewing inference configuration records 8.4.95 as its tested version. The unified backend imports the model pipelines in one Python environment. Resolve and validate a compatible package set before enabling all local models together; the API-only requirements file does not install every model-runtime dependency.

For an alternative deployment, `AI_SERVICE_URL` lets the backend forward the uploaded image and modality to an external inference service. The external service must return the findings payload expected by the backend.

## Running the application

### Start the backend

From the `backend/` directory, with the virtual environment active:

```bash
uvicorn app.main:app --reload --port 8000
```

At application startup, SQLAlchemy creates the configured tables. When local model mode and model preloading are enabled, the registry attempts to load the Panoramic, Periapical, and Bitewing models.

### Start the frontend

From the `frontend/` directory:

```bash
npm run dev
```

The frontend reads its API base address from `VITE_API_URL`. Configure that variable for the backend instance you are running. The development server prints its access address when it starts.

### Production frontend build

```bash
npm run lint
npm run build
```

The generated production assets are written by Vite to the frontend build directory.

## API surface

The backend exposes authenticated REST operations under these route groups. The table lists route patterns only; it does not expose development-instance URLs.

| Area | Route pattern | Operations |
|---|---|---|
| Authentication | `/api/auth` | Register and sign in |
| Doctor profile | `/api/doctors/me` | Read/update profile and change password |
| Patients | `/api/patients` | Create, list/search, read, update, delete |
| X-rays | `/api/xrays` | Upload, list, read, delete, retrieve original/annotated image |
| AI result callback | `/api/xrays/{id}/results` | Accept findings from a configured external AI service using the shared API key |
| Reports | `/api/reports` | List/search, read details, update clinician notes |
| Dashboard | `/api/dashboard/stats` | Clinician-scoped summary and recent activity |

Radiograph uploads are sent as multipart form data with `patient_id`, `xray_type`, and `file`. Supported imaging types are `Panoramic`, `Periapical`, and `Bitewing`.

## Testing and CI

### Backend API tests

From the `backend/` directory:

```bash
python -m pytest tests/test_api.py -q
```

These tests cover authentication, registration conflicts, bearer-token access, clinician-level patient/X-ray/report isolation, image upload validation, report notes, dashboard data, password changes, and the external AI-result callback.

### Real-model integration test

The separate integration test loads the actual local model weights and runs one image through each modality:

```bash
python -m pytest tests/test_ai_integration.py -q
```

Run this only after installing the model-runtime dependencies and ensuring all model checkpoints are present. It is more resource-intensive than the mock API tests.

### Automated checks

The GitHub Actions workflow runs:

- Backend API tests with `USE_MOCK_AI=true`.
- Frontend dependency installation.
- ESLint.
- TypeScript compilation and the Vite production build.

The current CI workflow does **not** run the real-model integration test. A passing CI badge therefore verifies the API test suite and frontend checks, not clinical accuracy or a complete real-model evaluation.

## Security and data handling

- Passwords are stored as bcrypt hashes.
- Authenticated application requests use JWT bearer tokens.
- Patient, X-ray, and report queries are scoped to the current clinician.
- The API returns not-found responses for records owned by another clinician, avoiding disclosure that another clinician's record exists.
- Uploads are checked as actual image files, not only by extension; PNG and JPEG are accepted.
- The application enforces a configurable upload-size limit.
- Source and annotated images are stored outside the relational rows and served through protected endpoints.

Before any hosted deployment, review secret management, transport security, CORS restrictions, database backups, storage permissions, retention/deletion policy, audit logging, and applicable privacy requirements. Do not commit `.env` files, credentials, patient data, or identifiable radiographs. Use synthetic or properly de-identified data for public demonstrations.

## Known limitations

- The application and models have not undergone independent clinical validation.
- Model metrics come from different datasets and evaluation protocols; they are not directly comparable as a single leaderboard.
- Periapical caries predictions have a substantial false-positive burden.
- Panoramic quadrant estimates are approximate and do not provide validated FDI tooth numbering.
- Bitewing metrics are from a development-validation split and use box-level matching after tiled inference.
- Filename-derived dataset grouping does not prove patient-level independence.
- The dataset labels have not all been independently adjudicated by dentists.
- The backend creates tables at startup; a formal database-migration workflow is not currently included.
- No public hosted production service is included in this repository.

## Related model repository

The Bitewing checkpoints, model card, checksum file, training records, and full-image validation comparison are also maintained in the dedicated [Dentora Bitewing repository](https://github.com/ahmed1-khaled/dentora-bitewing).

## Dataset references and reuse

The project documentation records the following dataset sources:

- **MOPG-7 panoramic X-rays:** [Mendeley Data — DOI 10.17632/24wytrvtcz.1](https://doi.org/10.17632/24wytrvtcz.1).
- **Periapical lesions, restorations, and tooth decay:** [Mendeley Data — DOI 10.17632/znby8r7bvc.1](https://doi.org/10.17632/znby8r7bvc.1).
- **Bitewing caries annotations:** the project records a Roboflow dataset export. Confirm its current dataset version and terms at the source before reuse or redistribution.

Dataset access does not automatically grant permission to redistribute the source images, labels, or derived exports. Review the licence and terms for each dataset before commercial or public use.

## Contributing

Bug reports and improvements are welcome. Before submitting a change:

1. Describe the issue or proposed improvement and the affected modality.
2. Keep model weights, code, dataset versions, and evaluation settings traceable.
3. Add or update tests for backend behaviour where practical.
4. Run the backend API tests and frontend lint/build checks.
5. Document metric changes with the dataset split, matching rule, confidence threshold, and whether the evaluation data was used for model selection.

Avoid including patient-identifiable data or real radiographs in issues and pull requests.

## License and project credits

No `LICENSE` file is currently included in this repository. Until a licence is added by the appropriate project contributors, do not assume the source code, trained weights, or datasets are released under a permissive open-source licence.

Dentora was developed as a collaborative project. Public contribution history includes [Ahmed Khaled](https://github.com/ahmed1-khaled) and [Ahmed-Mohsen-101](https://github.com/Ahmed-Mohsen-101).

---

**Dentora is intended to support professional review, not replace it.**
