# Dentora Frontend — React + TypeScript

The frontend is the clinician-facing web application for Dentora. It provides account access, patient management, radiograph intake, AI-result review, clinical notes, report history, and dashboard summaries.

For the full project workflow, setup, model details, and system architecture, see the [root Dentora README](../README.md).

## Responsibilities

- Present the public home, registration, and login pages.
- Protect clinician-only routes.
- Store the authenticated clinician session details in browser storage.
- Call the FastAPI backend using the shared API client.
- Upload a selected radiograph and its modality.
- Display the original and annotated image, candidate findings, status, and score.
- Save clinician notes and generate a downloadable HTML medical report.
- Display patient, X-ray, analysis, report, and recent-activity summaries.

## Technology

| Technology | Role |
|---|---|
| React 19 | Component-based user interface |
| TypeScript | Static typing for pages, API contracts, and view models |
| Vite | Development server and production bundler |
| React Router | Route definitions and navigation |
| Lucide React | Interface icons |
| ESLint | Source-code linting |

The CI workflow uses Node.js 22 and installs the exact dependency graph from `package-lock.json`.

## Application structure

~~~text
frontend/
├── public/
│   ├── favicon.svg
│   └── icons.svg
├── src/
│   ├── components/
│   │   ├── ProtectedRoute.tsx
│   │   └── Sidebar.tsx
│   ├── pages/
│   │   ├── Home.tsx
│   │   ├── Login.tsx
│   │   ├── Register.tsx
│   │   ├── Dashboard.tsx
│   │   ├── Patients.tsx
│   │   ├── UploadXray.tsx
│   │   ├── AnalysisResults.tsx
│   │   ├── Reports.tsx
│   │   └── Profile.tsx
│   ├── services/
│   │   └── api.ts
│   ├── utils/
│   │   └── reportDownload.ts
│   ├── App.tsx
│   ├── App.css
│   └── index.css
├── package.json
└── package-lock.json
~~~

### Page responsibilities

| Page | Main functionality |
|---|---|
| Home | Project landing page and navigation to account access |
| Login / Register | Clinician account entry and session setup |
| Dashboard | Aggregate counts and recent analyses |
| Patients | Search and manage clinician-owned patient records |
| Upload X-ray | Choose/create a patient, select modality, preview and upload an image |
| Analysis Results | Poll pending analysis, load protected images, compare original/annotated views, review findings |
| Reports | Search report history and open a report |
| Profile | View and update clinician details and password |

## Frontend-to-backend data flow

The application uses a shared API client in `src/services/api.ts`.

1. The user signs in or registers.
2. The access token and clinician profile are stored in browser local storage.
3. Protected routes check whether a token is present.
4. The API helper attaches the bearer token to authenticated requests.
5. When an X-ray is uploaded, the client sends `patient_id`, `xray_type`, and the file as multipart form data.
6. The results page retrieves the X-ray record and polls again while its status remains `pending`.
7. Protected image endpoints are fetched as blobs with the bearer token; blob URLs are revoked when the page no longer needs them.
8. The user can save report notes and download a generated HTML report.

### API client functions

The shared client exposes typed methods for:

- Authentication and current clinician profile.
- Patient listing, creation, update, and deletion.
- X-ray upload, listing, retrieval, and deletion.
- Report listing, detail retrieval, and note updates.
- Dashboard summary retrieval.
- Authenticated original/annotated image loading.

## Installation

Requirements:

- Node.js 22 or a compatible current release.
- npm.
- The Dentora backend running in the same environment or reachable through an API base address.

From the repository root:

```bash
cd frontend
npm ci
```

## Configuration

The frontend reads the API base address from the Vite environment variable:

```text
VITE_API_URL=<backend-api-base-address>
```

Configure the value for the backend environment you are using. Do not commit private deployment addresses, tokens, or secret values to the public repository.

The API client uses a development fallback when `VITE_API_URL` is not defined. For a shared or hosted environment, set the variable explicitly.

## Run and build

Start the development server:

```bash
npm run dev
```

Run ESLint:

```bash
npm run lint
```

Create a production build:

```bash
npm run build
```

Preview a production build locally:

```bash
npm run preview
```

The build script runs TypeScript project checks before Vite creates the optimized frontend bundle.

## UI and API behaviour

### Authentication

- Successful login stores the JWT access token and clinician profile.
- The API helper adds the bearer token to requests.
- When a protected request returns HTTP 401, the client clears the stored session and redirects to the login route.
- Protected pages are wrapped by `ProtectedRoute`.

### Upload flow

The upload page supports the three backend-defined modality values:

- `Panoramic`
- `Periapical`
- `Bitewing`

The visible file picker accepts PNG/JPEG. The backend remains responsible for validating the actual image content and enforcing the maximum file size.

### Results and reports

- The results page checks the analysis status and polls while it is `pending`.
- Original and annotated images are loaded through authenticated image endpoints.
- Findings display their name, status, description, and numeric confidence score.
- Clinician notes are saved through the report API.
- The report utility builds a downloadable HTML report using the X-ray, findings, image, and notes data.

The score shown in the interface is the model confidence output supplied by the backend. It is not a calibrated probability or an independent clinical interpretation.

## Quality checks and CI

The Dentora GitHub Actions workflow runs:

- `npm ci`
- `npm run lint`
- `npm run build`

The frontend is checked together with the backend API test job on relevant source changes.

## Security and privacy considerations

- The current client stores the JWT in local storage. This is convenient for the prototype, but a production threat model should assess the XSS implications and consider a safer session architecture.
- The frontend should not persist patient records or radiographs in its own source tree.
- Do not include real patient information, radiographs, credentials, tokens, or private deployment settings in screenshots, issues, or commits.
- Backend authorization remains the security boundary; hiding a page in the frontend is not access control.

## Current limitations

- The frontend does not provide a role-based multi-user administration console; it is organized around the authenticated clinician.
- The results page polls while an analysis is pending; a real-time notification channel is not included.
- The downloadable report is generated client-side as HTML; a server-side PDF/report-rendering service is not included.
- Clinical correctness depends on the backend/model pipeline and must be confirmed by a qualified professional.

## Related files

- [Backend API service](../backend/README.md)
- [Main Dentora README](../README.md)
- [Report HTML generation utility](src/utils/reportDownload.ts)
- [Shared API client](src/services/api.ts)


## Model notebooks and result examples

The frontend displays the findings and annotated images returned by the modality-specific AI pipelines. The underlying experiments and actual test-set result figures are documented in the [main Dentora README](../README.md#model-notebooks-and-visual-results).

- [Panoramic model notebook](../ai_models/panoramic/Dentora%20Panoramic%20Model/Dentora_MOPG7_v3.ipynb)
- [Periapical model notebook](../ai_models/periapical/dentora_periapical/notebook/Dentora_Periapical_YOLO_Segmentation.ipynb)
- [Bitewing validation-analysis notebook](https://github.com/ahmed1-khaled/dentora-bitewing/blob/main/notebooks/bitewing-validation-analysis.ipynb)
