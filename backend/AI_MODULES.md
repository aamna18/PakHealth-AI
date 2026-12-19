# PakHealth AI - AI Backend Modules

## 1. Purpose

The AI module provides synthetic-data demonstrations for:

1. Medical document extraction
2. Structured report mapping
3. Medical history summarisation
4. Rule-based laboratory indicators
5. A synthetic-record healthcare assistant

The current Gemini integration is restricted to synthetic demonstration data.

## 2. Technology

| Component | Technology |
|---|---|
| Backend | Python / FastAPI |
| AI provider | Google Gemini |
| Python SDK | google-genai |
| Database | Supabase PostgreSQL |
| Validation | Pydantic |
| Tests | Pytest |

The configured model is maintained in `services/ai/client.py`.

## 3. Module structure

```text
backend/app/
├── api/
│   └── ai.py
├── schemas/
│   ├── ai.py
│   ├── ai_review.py
│   ├── ai_summary.py
│   ├── ai_alerts.py
│   └── ai_assistant.py
└── services/
    └── ai/
        ├── client.py
        ├── gemini_service.py
        ├── record_mapper.py
        ├── history_summary_service.py
        ├── alert_service.py
        ├── assistant_service.py
        ├── input_validation.py
        └── report_persistence_service.py
```

## 4. API endpoints

All AI routes are protected by the AI demo-mode dependency and authenticated-user dependency. The handlers also require the patient role.

| Method | Endpoint | Function |
|---|---|---|
| POST | `/api/ai/extract-report` | Extract a PDF or image into a review draft |
| POST | `/api/ai/review-report` | Confirm and persist reviewed synthetic report data |
| POST | `/api/ai/summarize-history` | Summarise supplied synthetic records |
| POST | `/api/ai/detect-alerts` | Detect supplied abnormal flags or out-of-range indicators |
| POST | `/api/ai/assistant` | Answer a question using supplied synthetic records |

## 5. Report extraction and persistence workflow

### Stage 1 - Upload and extraction

The patient uploads a PDF or supported image.

The API checks:
- Authenticated patient role
- File content type
- File signature
- Empty files
- Maximum 15 MB upload size
- Designated synthetic demo account

Only then is the document passed to Gemini.

The extraction service requests structured JSON and validates the response with Pydantic. It does not intentionally diagnose, interpret or recommend treatment.

### Stage 2 - Create a review draft

The extracted JSON is stored in `ai_demo_report_drafts`.

Each draft:
- Belongs to the authenticated patient's database record.
- Has a UUID.
- Expires after 30 minutes.
- Has a `consumed_at` marker.
- Is not reusable after successful confirmation.

The uploaded binary file is not stored by this workflow.

### Stage 3 - Patient review and confirmation

The client submits:
- `draft_id`
- Reviewed document type and details
- Reviewed laboratory results
- Medication details
- `patient_confirmed = true`

The backend resolves the patient from the authenticated profile. It does not trust a patient ID supplied by the client.

### Stage 4 - Atomic database persistence

The database confirmation function validates that:
- The authenticated profile is a patient.
- The account is designated as a synthetic demo account.
- The draft belongs to that patient.
- The draft has not expired.
- The draft has not already been consumed.

On successful confirmation, the transaction creates:

1. A row in `medical_records`
2. Associated rows in `lab_results`
3. An audit entry in `audit_logs`
4. A consumed timestamp on the draft

The medical record remains `pending` verification.

The original Gemini extraction is retained alongside the patient's reviewed data.

Extracted medication details are currently kept in the medical record JSON. Separate `prescriptions` and `prescription_items` rows are not created by this workflow.

## 6. Database migrations

Apply these migrations in numerical order:

1. `202612190001_initial_schema.sql`
2. `202612190002_healthcare_indexes.sql`
3. `202612190003_ai_demo_record_persistence.sql`
4. `202612190004_ai_demo_report_drafts.sql`
5. `202612190005_healthcare_schema_fixes.sql`

The `service_role` is permitted to execute the confirmation function. Browser roles `anon` and `authenticated` are not granted execution permission.

The backend's privileged client must never be exposed to a frontend application.

## 7. Synthetic medical history summarisation

Endpoint:

`POST /api/ai/summarize-history`

Accepts a bounded set of synthetic records and returns a structured summary.

The service:
- Limits the number and size of records.
- Rejects duplicate record IDs.
- Validates JSON serialisability.
- Checks that returned evidence IDs belong to the supplied records.
- Does not persist the generated summary.

## 8. Rule-based indicators

Endpoint:

`POST /api/ai/detect-alerts`

The service identifies:
- Explicitly reported abnormal flags.
- Values below a supplied reference range.
- Values above a supplied reference range.

It does not provide a diagnosis or make a clinical decision. Reference ranges must be supplied with the input.

## 9. Synthetic-record assistant

Endpoint:

`POST /api/ai/assistant`

The assistant answers questions using supplied synthetic records.

It validates input records and verifies that returned evidence IDs belong to the supplied input.

It is not a medical advice or diagnostic service.

## 10. Configuration

Configuration is read from `backend/.env`.

Relevant variables:

```env
GEMINI_API_KEY=
AI_DEMO_MODE=false
```

For synthetic demonstrations only, configure a valid Gemini API key and enable AI demo mode in an isolated development environment.

Do not enable this workflow for real patient reports.

## 11. Tests

Run from the project root:

```powershell
$env:PYTHONPATH = (Resolve-Path .\backend).Path
python -m pytest .\backend\tests -v
```

The current offline suite contains 42 passing tests.

The suite includes schema validation, record mapping, alert detection, API request handling, authentication checks and a mocked persistence-service date test.

Mocked tests do not establish live database or live Gemini integration.

## 12. Limitations and production requirements

The current AI workflow is a development demonstration, not a validated clinical system.

Before real-world healthcare use, the project requires:

- An AI provider and contractual arrangement approved for the intended healthcare data processing.
- Privacy, security, consent and regulatory review.
- Secure document storage, access, retention and deletion controls.
- Clinical verification and governance of extracted data.
- Further role-based access and audit review.
- Rate limiting, robust file parsing and malware scanning.
- End-to-end tests against a dedicated non-production Supabase environment.
- Separate prescription persistence and verification workflow.
- Independent security assessment.

Never submit real patient reports or identifiable health information to the current Gemini demonstration workflow.
