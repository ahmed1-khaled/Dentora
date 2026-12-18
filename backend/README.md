# Dentora Backend — FastAPI Service

The backend is the application API and orchestration layer for Dentora. It manages clinician identity, patient records, radiograph uploads, background analysis, findings, reports, and dashboard summaries.

For the complete product overview, modality metrics, system diagrams, and end-to-end setup, see the [root project README](../README.md) and [technical documentation](../documentation/README.md).

## Responsibilities

- Expose authenticated REST operations for the React frontend.
- Register and authenticate clinicians using JWT bearer tokens.
- Enforce clinician-level ownership for patients, X-rays, and reports.
- Validate uploaded image files and store the original image outside the database.
- Dispatch each X-ray to the matching Panoramic, Periapical, or Bitewing pipeline.
- Run analysis in a FastAPI background task and persist findings and annotated previews.
- Create a report for each completed X-ray and allow clinicians to save notes.
- Support dashboard summaries and an optional external AI service integration.

## Architecture and code map

~~~text
backend/
├── app/
│   ├── routers/
│   │   ├── auth.py        # Registration and sign-in
│   │   ├── doctors.py     # Current clinician profile
│   │   ├── patients.py    # Clinician-owned patient records
│   │   ├── xrays.py       # Upload, image retrieval, AI callback
│   │   ├── reports.py     # Reports and clinician notes
│   │   └── dashboard.py   # Summary counts and recent activity
│   ├── services/
│   │   ├── ai_service.py  # Mock / external / local inference bridge
│   │   ├── ai_models.py   # Unified local model registry
│   │   ├── analysis.py    # Background analysis and result persistence
│   │   └── storage.py     # Image validation and file storage
│   ├── config.py          # Environment-backed settings
│   ├── database.py        # SQLAlchemy engine and session factory
│   ├── deps.py            # Database and authenticated-doctor dependencies
│   ├── models.py          # ORM entities
│   ├── schemas.py         # Pydantic request/response schemas
│   ├── security.py        # Password hashing and JWT helpers
│   └── main.py            # FastAPI app and router registration
├── tests/
│   ├── test_api.py
│   └── test_ai_integration.py
├── .env.example
└── requirements.txt
~~~

## Requirements

- Python 3.11 or a compatible newer version.
- pip and virtual-environment support.
- Git.
- For local inference: compatible PyTorch, Ultralytics, OpenCV, NumPy, Pillow, and the modality checkpoints under the repository's `ai_models/` directory.

The base `requirements.txt` installs the API, database, validation, image, and test dependencies. It does not install every large model-runtime dependency.

## Install and configure

From the repository root:

```bash
cd backend
python -m venv .venv
```

Activate:

**Windows PowerShell**
```powershell
.\.venv\Scripts\Activate.ps1
```

**Linux / macOS**
```bash
source .venv/bin/activate
```

Install the API dependencies and create a local environment file:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Windows:
```powershell
Copy-Item .env.example .env
```

Linux / macOS:
```bash
cp .env.example .env
```

Generate a unique JWT signing secret and place it in `.env`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Do not use the example placeholder secret outside a disposable local test environment.

## Runtime modes

The AI service supports three modes, selected through environment configuration:

| Mode | Configuration | Behaviour |
|---|---|---|
| Mock | `USE_MOCK_AI=true` and no external URL | Returns deterministic demonstration findings for API/UI development and tests |
| Local models | `USE_MOCK_AI=false` and no external URL | Loads the integrated Panoramic, Periapical, and Bitewing model registry |
| External service | Configure `AI_SERVICE_URL` | Sends the image and modality to an external inference service and validates the returned findings payload |

### Local model configuration

The repository's `ai_models/` folder is discovered by default. Optional settings include:

| Variable | Purpose |
|---|---|
| `USE_MOCK_AI` | Selects mock findings or real inference |
| `PRELOAD_MODELS` | Attempts to load the three local models during startup |
| `AI_DEVICE` | Selects `auto`, `cpu`, or a supported accelerator identifier |
| `AI_MODELS_DIR` | Overrides the directory containing the modality folders |
| `AI_SERVICE_URL` | External AI inference endpoint |
| `AI_SERVICE_KEY` | Shared key sent to the external service or used by its result callback |

**Version compatibility:** the Periapical model card records Ultralytics 8.4.21, while the Bitewing configuration records 8.4.95 as its tested version. The unified registry imports the model implementations in the same Python environment. Validate a compatible package set before enabling all real local models together. The base API requirements intentionally do not claim to solve that model-runtime compatibility issue.

## Run the API

From the `backend/` directory, with the environment active:

```bash
uvicorn app.main:app --reload --port 8000
```

The application creates the SQLAlchemy tables during startup. The default database is SQLite. A different SQLAlchemy-compatible database URL can be configured through `DATABASE_URL`; install the matching database driver separately.

## API route groups

| Prefix | Main operations |
|---|---|
| `/api/auth` | Registration, login, and token form endpoint |
| `/api/doctors/me` | Read/update profile and change password |
| `/api/patients` | Create, list/search, read, update, and delete |
| `/api/xrays` | Upload, list, read, delete, and retrieve source/annotated images |
| `/api/xrays/{id}/results` | Receive result payloads from an external AI service |
| `/api/reports` | List/search, read detail, and update notes |
| `/api/dashboard/stats` | Clinician-specific summary and recent activity |

### X-ray upload contract

The upload operation uses multipart form data with:

- `patient_id`: an existing patient owned by the signed-in clinician.
- `xray_type`: `Panoramic`, `Periapical`, or `Bitewing`.
- `file`: PNG or JPEG image.

The default maximum upload size is 15 MB. A valid upload creates a `pending` X-ray record. The background analysis task later changes it to `completed` or `failed`.

## Data model

| Model | Important fields |
|---|---|
| `Doctor` | Name, email, phone, specialization, bcrypt password hash |
| `Patient` | `doctor_id`, demographics, creation time |
| `Xray` | `doctor_id`, `patient_id`, modality, image references, status |
| `Finding` | `xray_id`, label, confidence (0–100), description, status |
| `Report` | `doctor_id`, unique `xray_id`, status, clinician notes |

Original image bytes are stored in the configured upload directory. The database stores relative file paths and metadata. Deleting a patient cascades through associated X-rays, findings, and reports and removes the corresponding files.

## Security model

- Passwords are hashed with bcrypt; plaintext passwords are not persisted.
- The API issues JWT bearer tokens.
- Protected routes resolve the current clinician from the token.
- Patient, X-ray, and report queries are scoped by the authenticated `doctor_id`.
- Attempts to access another clinician's records return not-found responses.
- The image endpoints are protected by the same clinician ownership check.
- Uploaded data is validated as an actual PNG or JPEG image, not only by filename extension.
- The external AI result callback is protected with `AI_SERVICE_KEY` when that integration is enabled.

This is an application-level security design, not a substitute for a production security audit, access-control review, or privacy assessment.

## Tests

### API tests with Mock AI

```bash
python -m pytest tests/test_api.py -q
```

The API test module covers authentication, duplicate registration, invalid tokens, patient/X-ray/report ownership isolation, upload validation, reports and dashboard flow, profile updates, password changes, and the external AI result callback.

### Real-model integration test

```bash
python -m pytest tests/test_ai_integration.py -q
```

This test requires the actual model dependencies and all three model checkpoints. It runs a synthetic image through each modality and checks that findings, annotated images, and report records are persisted. It is not part of the current lightweight GitHub Actions job.

## Engineering notes and current limitations

- Analysis uses FastAPI in-process background tasks. A durable job queue is not currently included; long-running production workloads should use a persistent worker system.
- Database tables are created from ORM metadata at startup. A versioned Alembic migration workflow is not currently included in this backend.
- The API-only requirements file does not pin a fully compatible local AI runtime for all three model families.
- The current tests validate application behaviour and integration contracts; they do not establish clinical safety or diagnostic accuracy.

## Related documentation

- [Dentora project overview and full setup](../README.md)
- [System architecture, data-flow diagrams, database model, and model evaluation](../documentation/README.md)
- [Unified AI model registry](app/services/ai_models.py)
- [Backend API tests](tests/test_api.py)


## AI model notebooks and evaluation evidence

The model research and result galleries are documented in the [main Dentora README](../README.md#model-notebooks-and-visual-results).

- [Panoramic MOPG-7 notebook](../ai_models/panoramic/Dentora%20Panoramic%20Model/Dentora_MOPG7_v3.ipynb)
- [Periapical training and test-evaluation notebook](../ai_models/periapical/dentora_periapical/notebook/Dentora_Periapical_YOLO_Segmentation.ipynb)
- [Bitewing V3/V5 validation-analysis notebook](https://github.com/ahmed1-khaled/dentora-bitewing/blob/main/notebooks/bitewing-validation-analysis.ipynb)

These notebooks describe the model experiments. They are separate from the API test suite: the standard GitHub Actions backend job uses Mock AI and does not retrain or evaluate the real radiograph models.
