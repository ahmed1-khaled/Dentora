# Dentora — Public Project Documentation

**AI-assisted dental X-ray analysis and case-management platform**

Dentora is a browser-based decision-support prototype that brings dental radiograph review, patient records, AI-assisted findings, and report history into one clinician workflow. It supports three imaging modalities—Panoramic, Periapical, and Bitewing—and routes each image to a modality-specific AI pipeline.

> **Clinical-use notice:** Dentora is a research and decision-support prototype, not an autonomous diagnostic system. AI outputs are candidate findings that must be reviewed by a qualified dental professional. Confidence scores are not calibrated probabilities of disease, and the absence of a detected finding does not rule out disease. The supplied project evidence does not establish clinical validation or regulatory clearance.

This page is the public-facing technical overview. It intentionally excludes personal contact details, credentials, patient information, local databases, private uploads, and internal security-review notes. The diagrams below are editable Mermaid diagrams derived from the documented application structure and data model.

## 1. Project goals and scope

### Goals

- Provide one workflow for uploading and reviewing Panoramic, Periapical, and Bitewing radiographs.
- Use a dedicated inference pipeline for each imaging modality.
- Display candidate findings with confidence values and visual localisation (boxes or segmentation masks).
- Keep patient, radiograph, finding, and report records associated with the authenticated clinician.
- Support clinician review, notes, report export, and dashboard summaries.
- Report model evaluation results together with dataset context and limitations.

### Delivered capabilities

| Area | Capability |
|---|---|
| Clinician account | Registration, login, profile management, and password change |
| Patient management | Create, search, view, update, and delete clinician-owned patient records |
| X-ray workflow | Upload PNG/JPEG images and choose the correct modality |
| AI analysis | Modality-specific inference, findings, confidence values, and annotated images |
| Review | Compare original and annotated images and inspect findings |
| Reports | Report history, clinician notes, and HTML report export |
| Dashboard | Patient, X-ray, analysis, and report summaries |

### Current scope boundaries

Dentora does not provide autonomous diagnosis or treatment recommendations. Clinical-grade validation across hospitals, scanners, and populations; FDI tooth numbering and precise per-tooth mapping; a bone-loss model; and a publicly hosted production service are not established by the supplied project evidence. These remain outside the evidenced delivered scope.

## 2. System architecture

The application follows a layered web architecture. The React client communicates with a FastAPI REST API. The backend handles authentication, validation, ownership rules, persistence, file storage, and AI orchestration. A model registry selects the inference pipeline according to the selected X-ray modality.

~~~mermaid
flowchart TB
    D[Doctor / Clinician] -->|Browser interaction| FE[React + TypeScript Frontend]
    FE <-->|HTTPS / REST API| API[FastAPI Backend]
    API --> AUTH[Authentication & Access Control]
    API --> PAT[Patient and X-ray Services]
    API --> REP[Reports and Dashboard Services]
    API --> ORCH[AI Orchestration / Model Registry]
    PAT <--> DB[(SQLite Database via SQLAlchemy)]
    REP <--> DB
    ORCH --> PAN[Panoramic Pipeline]
    ORCH --> PER[Periapical Pipeline]
    ORCH --> BIT[Bitewing Pipeline]
    ORCH <--> FS[(Private Image File Storage)]
    PAT <--> FS
~~~

### Component responsibilities

| Component | Responsibility |
|---|---|
| Frontend | Navigation, forms, patient screens, upload, result review, reports, and dashboard |
| API routers | HTTP endpoints, request validation, response schemas, and access checks |
| Identity and access | Token-based authentication and authenticated-clinician context |
| Persistence | SQLAlchemy models and relational records |
| AI orchestration | Model loading, modality dispatch, inference, and output adaptation |
| File storage | Image validation, storage, retrieval, and deletion |
| Tests | API workflow and model/database integration checks |

## 3. Context and data-flow diagrams

### Context-level data flow

The clinician is the external actor. Dentora receives account, patient, and radiograph actions; reads and writes application records; stores original/annotated image files; and returns analysis results and reports.

~~~mermaid
flowchart LR
    DOC[Doctor / Clinician]
    SYS((Dentora Platform))
    DB[(D1: Application Database)]
    FILES[(D2: X-ray File Storage)]
    DOC -->|Sign-in, patient details, X-ray upload, review actions| SYS
    SYS -->|Dashboard, findings, images, reports| DOC
    SYS <-->|Clinician, patient, X-ray, finding, report records| DB
    SYS <-->|Original and annotated radiograph files| FILES
~~~

### Level-1 data flow

~~~mermaid
flowchart TB
    DOC[Doctor]
    P1((1. Authentication & Profile))
    P2((2. Patient Management))
    P3((3. X-ray Upload & Validation))
    P4((4. Modality-specific AI Analysis))
    P5((5. Review & Report Management))
    D1[(Clinician / Patient / X-ray / Finding / Report Data)]
    D2[(Original / Annotated Image Files)]
    DOC --> P1
    P1 <--> D1
    DOC --> P2
    P2 <--> D1
    DOC --> P3
    P3 -->|Validated image and modality| P4
    P3 <--> D1
    P3 --> D2
    P4 -->|Findings and processing status| D1
    P4 -->|Annotated image| D2
    DOC --> P5
    P5 <--> D1
    P5 <--> D2
    P5 -->|Results, notes, and reports| DOC
~~~

## 4. Main application workflow

1. A clinician registers or signs in.
2. The clinician creates or selects a patient record.
3. The clinician uploads a PNG/JPEG radiograph and selects Panoramic, Periapical, or Bitewing.
4. The backend validates the upload and creates a pending X-ray record.
5. The model registry dispatches the image to the matching modality-specific pipeline.
6. The backend stores findings, confidence values, processing status, and any annotated image.
7. The clinician reviews the original image alongside the AI output and may add clinical notes.
8. The application makes the case available in patient history and report views.

~~~mermaid
sequenceDiagram
    actor Doctor
    participant UI as React Frontend
    participant API as FastAPI
    participant DB as SQL Database
    participant Store as Image Storage
    participant AI as Model Registry

    Doctor->>UI: Select patient, modality, and image
    UI->>API: Submit authenticated upload
    API->>API: Validate request and image
    API->>DB: Create pending X-ray record
    API->>Store: Save original image
    API-->>UI: Return X-ray identifier and pending state
    API->>AI: Dispatch by modality
    AI-->>API: Findings and annotated output
    API->>DB: Save findings and completion status
    API->>Store: Save annotated image
    Doctor->>UI: Open analysis result
    UI->>API: Request owned X-ray and result data
    API->>DB: Retrieve X-ray, findings, and report
    API->>Store: Retrieve protected images
    API-->>UI: Return review data
    Doctor->>UI: Review and save notes
~~~

### X-ray processing states

~~~mermaid
stateDiagram-v2
    [*] --> Pending: Upload accepted
    Pending --> Completed: Analysis and result persistence succeed
    Pending --> Failed: Validation / inference / processing failure
    Completed --> [*]
    Failed --> [*]
~~~

## 5. Database design

The delivered relational model uses five principal entities: doctors, patients, X-rays, findings, and reports. Image bytes are stored in the file system; the X-ray record stores file references and metadata.

~~~mermaid
erDiagram
    DOCTOR ||--o{ PATIENT : owns
    DOCTOR ||--o{ XRAY : owns
    DOCTOR ||--o{ REPORT : owns
    PATIENT ||--o{ XRAY : contains
    XRAY ||--o{ FINDING : produces
    XRAY ||--o| REPORT : has

    DOCTOR {
        int id PK
        string full_name
        string email
        string specialization
        datetime created_at
    }
    PATIENT {
        int id PK
        int doctor_id FK
        string name
        int age
        string email
        string phone
    }
    XRAY {
        int id PK
        int doctor_id FK
        int patient_id FK
        string xray_type
        string file_path
        string annotated_path
        string status
    }
    FINDING {
        int id PK
        int xray_id FK
        string name
        float confidence
        string description
        string status
    }
    REPORT {
        int id PK
        int doctor_id FK
        int xray_id FK
        string status
        string notes
        datetime created_at
    }
~~~

### Entity purpose and relationships

| Entity | Purpose | Relationship |
|---|---|---|
| Doctor | Clinician account and profile | Owns patients, X-rays, and reports |
| Patient | Patient demographics and clinician ownership | Can have multiple X-rays |
| X-ray | Modality, file references, status, and timestamp | Belongs to a patient; can have multiple findings and zero or one report |
| Finding | Model-generated label, confidence, and description | Belongs to one X-ray |
| Report | Report status, clinician notes, and timestamp | Belongs to a doctor and a unique X-ray |

The report-to-X-ray relationship is zero-or-one because the report's X-ray reference is unique. Foreign-key relationships and ownership identifiers are used to keep records connected to the relevant clinician. The diagram describes the implemented ORM model, not a separately approved database standard.

## 6. Technology stack

| Layer | Technologies | Use |
|---|---|---|
| Frontend | React 19, TypeScript, Vite, React Router, Lucide React | Browser interface and navigation |
| Backend | Python, FastAPI, Uvicorn, Pydantic | REST API and application services |
| ORM / Database | SQLAlchemy 2, SQLite | Relational persistence |
| Authentication | JWT (PyJWT), bcrypt | Authenticated sessions and password hashing |
| AI / Computer Vision | PyTorch, Ultralytics YOLO, OpenCV, Pillow, NumPy | Detection, segmentation, preprocessing, and visualisation |
| Testing | pytest, FastAPI TestClient | API and integration testing |

## 7. AI model pipelines and reported evaluation

Each modality uses a dedicated model path because the field of view, anatomy, and visual task differ between panoramic, periapical, and bitewing radiographs.

### 7.1 Panoramic

| Property | Documented configuration / result |
|---|---|
| Task | Object detection |
| Architecture | YOLOv8s, COCO-pretrained |
| Input size | 640 pixels |
| Classes | Missing Teeth, Dental Crown, Root Canal, Caries, Broken Down Teeth, Wisdom Teeth, No Target Findings |
| Dataset | MOPG-7; 1,941 images and 9,623 labelled boxes |
| Split | 1,551 train / 192 validation / 198 test |
| Test precision | 0.671 |
| Test recall | 0.713 |
| Test mAP50 | 0.684 |
| Test mAP50–95 | 0.288 |
| Runtime note | Approximately 10 ms/image reported on a Colab T4 GPU; hardware-specific, not a service-level guarantee |

The documented quadrant localisation is approximate and is not equivalent to FDI tooth numbering.

### 7.2 Periapical

| Property | Documented configuration / result |
|---|---|
| Task | Instance segmentation ensemble |
| Models | E1: YOLO11s-seg; E7: YOLOv8s-seg |
| Classes | Caries, Periapical Lesion, Restoration |
| Dataset | 916 source files; 666 unique radiographs after duplicate audit |
| Split | 464 train / 100 validation / 102 test |
| Matching criterion | Per-class metrics shown at mask IoU ≥ 0.30 |

| Class | Precision | Recall | F1 |
|---|---:|---:|---:|
| Restoration | 0.844 | 0.896 | 0.870 |
| Periapical lesion | 0.635 | 0.635 | 0.635 |
| Caries | 0.322 | 0.661 | 0.430 |

The caries result reflects a high false-positive burden at the selected operating point. Both model weights and the accompanying model-card configuration are required for the documented ensemble.

### 7.3 Bitewing

| Property | Documented configuration / result |
|---|---|
| Task | Caries instance segmentation |
| Checkpoint | YOLO segmentation; Caries-only class |
| Inference protocol | 2 × 2 overlapping tiles, mapped back to full-image coordinates, followed by global NMS |
| Input size | 640 pixels per tile |
| Validation data | 110 images and 492 ground-truth caries boxes |
| Confidence threshold | 0.17 |
| True positives | 402 |
| False positives | 121 |
| False negatives | 90 |
| Precision | 0.7686 |
| Recall | 0.8171 |
| Detection F1 | 0.7921 |

This is a development/validation result, not an independent external test or clinical-accuracy estimate. Reproducing the reported result requires the same tiled inference protocol and matching validation data; a simple whole-image prediction is not equivalent.

### How to interpret these metrics

- The three modality evaluations use different tasks, datasets, splits, and matching rules. Their metrics must not be directly compared as if they came from one benchmark.
- A confidence value is a model score, not a calibrated probability that a condition is present.
- “No Target Findings” means that no candidate passed the configured threshold; it does not prove that an image is disease-free.
- Dataset diversity, image acquisition differences, label quality, and class imbalance can affect performance.
- Clinical use requires independent validation and clinician review.

## 7.4 Reproducible notebooks and saved model outputs

The project includes two executed modality-specific notebooks:

| Modality | Notebook | Scope |
|---|---|---|
| Panoramic | [Dentora MOPG-7 notebook](../ai_models/panoramic/Dentora%20Panoramic%20Model/Dentora_MOPG7_v3.ipynb) | Data audit, EDA, augmentation and imbalance studies, final YOLOv8s detection, held-out test evaluation, confusion matrix, PR curve, and prediction gallery |
| Periapical | [Dentora Periapical notebook](../ai_models/periapical/dentora_periapical/notebook/Dentora_Periapical_YOLO_Segmentation.ipynb) | Duplicate/leakage analysis, annotator agreement, preprocessing and model experiments, E1/E7 ensemble selection, held-out test evaluation, error analysis, and segmentation gallery |

The Bitewing component is documented separately in the [Dentora Bitewing model repository](https://github.com/ahmed1-khaled/dentora-bitewing), which includes the [V3/V5 validation-analysis notebook](https://github.com/ahmed1-khaled/dentora-bitewing/blob/main/notebooks/bitewing-validation-analysis.ipynb), a validation comparison chart, and a reproducible full-image evaluation script. The original Bitewing training notebook is not currently tracked in the main application repository.

### Panoramic held-out test examples

![Panoramic model test metrics](../docs/results/panoramic-test-metrics.png)

![Panoramic confusion matrix and PR curve](../docs/results/panoramic-test-confusion-pr.png)

![Panoramic ground-truth vs prediction examples](../docs/results/panoramic-test-predictions.png)

### Periapical held-out test examples

![Periapical test confusion matrix](../docs/results/periapical-test-confusion-matrix.png)

![Periapical test precision-recall curve](../docs/results/periapical-test-pr-curve.png)

![Periapical reference annotations and model segmentation](../docs/results/periapical-test-gallery.png)

The Periapical gallery is derived from the held-out test portion of the cited Mendeley dataset (CC BY 4.0 as recorded in the project report). The Panoramic visual outputs are from the MOPG-7 notebook and its cited dataset (CC0 1.0 as recorded in the project report). Please review each source dataset's current terms before reusing the images.

## 8. API overview

The backend exposes REST endpoints grouped around these application capabilities:

| Area | Main route group | Purpose |
|---|---|---|
| Authentication | /api/auth | Registration and login |
| Doctor profile | /api/doctors/me | Read and update the current clinician profile |
| Patients | /api/patients | Create, search, view, update, and delete patient records |
| X-rays | /api/xrays | Upload and retrieve X-rays, images, findings, and processing status |
| Reports | /api/reports | Retrieve reports and update clinician notes |
| Dashboard | /api/dashboard/stats | Clinician-specific summary statistics |

Protected application operations use the authenticated clinician context. Route definitions and request schemas are maintained in the backend source.

## 9. Repository structure

~~~text
Dentora/
├── ai_models/
│   ├── panoramic/
│   ├── periapical/
│   └── bitewing/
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
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/
│   │   └── utils/
│   └── package.json
└── documentation/
    └── README.md
~~~

## 10. Local development setup

The repository root README is the source of truth for the latest setup instructions. The following is a concise local-development outline.

### Backend

~~~bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
# Windows:
copy .env.example .env
# macOS/Linux:
# cp .env.example .env
~~~

Review the local environment configuration before starting the API. Use a unique local secret, keep the real .env file out of version control, and choose mock or local-model inference intentionally. For local model inference, set USE_MOCK_AI=false and configure model preloading as appropriate for the machine.

Start the API from the backend directory:

~~~bash
uvicorn app.main:app --reload --port 8000
~~~


### Frontend

~~~bash
cd frontend
npm install
npm run dev
~~~

The Vite development server prints the local frontend URL. The frontend API base URL can be configured with VITE_API_URL.

### Verification commands

~~~bash
# From backend/
pytest

# From frontend/
npm run lint
npm run build
~~~

## 11. Testing and verification status

The source package includes API tests covering authentication, clinician-level record isolation, the main patient/X-ray/report workflow, upload validation, AI result handling, profile operations, and a real-model/database integration path.

The supplied final presentation reports:

- 4 API test functions passed.
- 1 real-model/database integration test passed.
- Frontend lint completed successfully.
- Frontend production build completed successfully.

These are results reported by the project presentation. Timestamped execution logs were not included in the supplied documentation pack, and the tests were not re-run while preparing this public page. Software integration tests do not constitute clinical validation.

## 12. Security, privacy, and responsible use

The documented application includes token-based authentication, password hashing, clinician-scoped data access, protected image retrieval, upload validation, and separated storage for radiograph files.

For any hosted or clinical environment:

- Never commit real environment secrets, patient records, radiographs, or local database files.
- Use only synthetic or properly de-identified examples in public demonstrations and issue discussions.
- Restrict access to authorised users and protect traffic and stored data using an environment-appropriate security design.
- Define retention, deletion, backup, and restore procedures before handling real patient information.
- Review applicable privacy, ethics, institutional, and regulatory requirements before clinical data collection or use.
- Keep a qualified clinician responsible for interpreting images and deciding on follow-up.

The presence of application security controls is not a substitute for an independent security audit or clinical governance review.

## 13. Known limitations and future work

| Area | Limitation / proposed improvement |
|---|---|
| Clinical evidence | Independent multi-clinic evaluation, clinician review, and local ethics/regulatory assessment are not evidenced |
| Model quality | Improve class-wise sensitivity, false-positive control, confidence calibration, and subgroup evaluation |
| Localisation | Add validated FDI tooth numbering and tooth-level mapping where labels support it |
| Model scope | Develop and independently evaluate the proposed bone-loss pipeline |
| Reliability | Add durable background job processing for deployments that require recovery after restarts |
| Engineering | Add continuous integration, pinned dependencies, structured monitoring, and backup/restore tests |
| Product | Improve audit trails, accessibility, and documented clinician feedback |

## 14. Project planning overview

The project documentation records DEPI submission checkpoints (not task start/end dates):

| Work package | Industry checkpoint | DEPI checkpoint |
|---|---:|---:|
| Project planning and management | 02 Oct 2026 | 16 Oct 2026 |
| Literature review | 09 Oct 2026 | 16 Oct 2026 |
| Requirements gathering | 09 Oct 2026 | 16 Oct 2026 |
| System analysis and design | 09 Oct 2026 | 06 Nov 2026 |
| Implementation | 16 Oct 2026 | 30 Nov 2026 |
| Testing, final presentation, and reports | 16 Oct 2026 | 04 Dec 2026 |

The collaborative project team includes [Ahmed Khaled](https://github.com/ahmed1-khaled), **Abdelrahman**, and [Ahmed Mohsen](https://github.com/Ahmed-Mohsen-101). The documented project-level workstreams covered project coordination, clinical workflow and requirements, backend/API/data management, frontend/user experience, and verification/handover. **AI model research, training, evaluation, and checkpoint ownership are credited solely to [Ahmed Khaled](https://github.com/ahmed1-khaled).** See [CONTRIBUTORS.md](../CONTRIBUTORS.md) for the project credits and the separate model-authorship statement.

## 15. Dataset and reference notes

The project report records the following dataset sources and terms. Check the original dataset pages and licences before redistributing datasets, sample images, labels, or derived assets.

- **MOPG-7 panoramic dataset:** Mendeley Data, DOI [10.17632/24wytrvtcz.1](https://doi.org/10.17632/24wytrvtcz.1), recorded in the project report as CC0 1.0.
- **Intraoral radiographic dataset for periapical lesions, restorations, and tooth decay:** Mendeley Data, DOI [10.17632/znby8r7bvc.1](https://doi.org/10.17632/znby8r7bvc.1), recorded in the project report as CC BY 4.0.
- **Bitewing caries data:** The project report identifies a Roboflow dataset for the bitewing model. Confirm the applicable dataset terms at its source before redistribution.

Additional technical references recorded in the project report:

- [Ultralytics YOLO tasks documentation](https://docs.ultralytics.com/tasks/)
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/)
- [FastAPI background tasks](https://fastapi.tiangolo.com/tutorial/background-tasks/)
- [SQLite Write-Ahead Logging](https://www.sqlite.org/wal.html)
- [Artificial intelligence for binary dental caries diagnosis using intraoral images and dental radiographs: a systematic review and meta-analysis](https://doi.org/10.1186/s12903-026-07770-4)

---

**Dentora is intended to assist clinical review—not replace professional judgement.** All model outputs should be interpreted in context by a qualified dental professional.
