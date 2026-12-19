# PakHealth AI - Installation and Developer Handover

This document explains how a team member can clone the repository, configure the backend, prepare Supabase and run the tests.

## 1. Prerequisites

Install the following:

- Git
- Python 3.14 (the current development environment)
- A Supabase project
- A code editor such as Visual Studio Code

The frontend is a static, dependency-free development interface. These instructions cover the backend, database and frontend.

## 2. Clone the repository

```powershell
git clone https://github.com/aamna18/PakHealth-AI.git
cd PakHealth-AI
```

Check the current branch:

```powershell
git branch --show-current
```

## 3. Create a Python virtual environment

Run from the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use this command for the current terminal session:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install --upgrade pip
pip install -r backend/requirements.txt
```

## 4. Configure environment variables

Create the local environment file:

```powershell
Copy-Item backend/.env.example backend/.env
notepad backend/.env
```

Set the following values using your own Supabase project credentials:

| Variable | Purpose |
|---|---|
| SUPABASE_URL | Supabase project URL |
| SUPABASE_PUBLISHABLE_KEY | Supabase publishable key |
| SUPABASE_SECRET_KEY | Supabase secret/service key; backend only |
| SUPABASE_JWKS_URL | Supabase Auth JWKS endpoint |
| CNIC_HASH_SECRET | Long random secret used for CNIC HMAC hashing |
| GEMINI_API_KEY | Optional Gemini API key for synthetic demonstrations |
| AI_DEMO_MODE | Set to false by default; true only for authorised synthetic demos |
| CORS_ALLOWED_ORIGINS | Comma-separated frontend development origins |

Generate a random CNIC hashing secret using:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Keep the same CNIC hashing secret for the lifetime of the database unless a planned data migration is performed.

Do not commit `backend/.env` or share its contents.

The Supabase secret key must remain exclusively on the backend. Never place it in frontend code.

## 5. Configure Supabase

Create a Supabase project.

Open its SQL Editor and apply the following files in this exact order:

| Order | Migration | Purpose |
|---|---|---|
| 1 | `202612190001_initial_schema.sql` | Initial tables, relationships, indexes and RLS |
| 2 | `202612190002_healthcare_indexes.sql` | Healthcare database indexes |
| 3 | `202612190003_ai_demo_record_persistence.sql` | Demo-account marker and atomic report persistence |
| 4 | `202612190004_ai_demo_report_drafts.sql` | Expiring report drafts and confirmation function |
| 5 | `202612190005_healthcare_schema_fixes.sql` | Supported allergy severity and atomic emergency-token consumption |

Run each migration once and verify that Supabase reports success before proceeding to the next.

The backend uses the privileged Supabase client. Its service key bypasses RLS, so application-level authentication and authorisation checks are essential.

## 6. Run the backend

From the repository root:

```powershell
python -m uvicorn app.main:app --reload --app-dir backend
```

Open:

- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- Health endpoint: http://127.0.0.1:8000/health
- Database health endpoint: http://127.0.0.1:8000/health/database

## 7. Run the frontend

In another PowerShell window at the repository root:

```powershell
python -m http.server 5173 --directory frontend
```

Open http://127.0.0.1:5173. The default backend API URL is http://127.0.0.1:8000; change it in the page header if needed. The configured `CORS_ALLOWED_ORIGINS` must include the frontend origin. The bundled default already allows `http://127.0.0.1:5173`.

## 8. Authentication and patient registration

Available initial endpoints include:

- `POST /api/patients/register`
- `POST /api/auth/login`
- `GET /api/auth/me`

Patient registration creates a Supabase Auth account, an application profile and a linked patient record.

For synthetic AI persistence testing, create a separate synthetic patient account. The newly registered profile must be explicitly marked `is_demo = TRUE` in Supabase. Do not mark an actual patient account as a demo account.

The AI extraction and persistence endpoints reject ordinary patient accounts.

## 9. AI demonstration configuration

The AI module uses Google Gemini for synthetic-data demonstrations.

Configure `GEMINI_API_KEY` and set `AI_DEMO_MODE=true` only in an authorised development environment.

The following endpoints are available:

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/ai/extract-report` | Extract a synthetic PDF/image report and create a review draft |
| POST | `/api/ai/review-report` | Confirm reviewed data and persist the synthetic report |
| POST | `/api/ai/summarize-history` | Summarise supplied synthetic history |
| POST | `/api/ai/detect-alerts` | Detect indicators in supplied synthetic laboratory data |
| POST | `/api/ai/assistant` | Answer questions using supplied synthetic records |

Report drafts expire after 30 minutes and are intended for single-use confirmation.

The persistence workflow creates a pending medical record, associated laboratory results and an audit entry in a database transaction.

Medication extraction is retained in the medical record JSON data. It does not currently create separate prescription and prescription-item rows.

The actual uploaded document is not stored by the AI extraction workflow.

## 10. Run automated tests

From the repository root:

```powershell
$env:PYTHONPATH = (Resolve-Path .\backend).Path
python -m pytest .\backend\tests -v
```

The current development test suite contains 42 passing offline tests.

Tests use mocked database and AI interactions where applicable. A passing offline suite does not prove that live Supabase persistence, Gemini requests or the complete workflow works against an external project.

## 11. Useful development commands

Compile the backend:

```powershell
python -m compileall -q backend/app
```

Run one test file:

```powershell
$env:PYTHONPATH = (Resolve-Path .\backend).Path
python -m pytest .\backend\tests\test_ai_api.py -v
```

Inspect Git changes:

```powershell
git status
git diff --check
```

## 12. Security and data handling

- Never commit `.env` files or API keys.
- Never expose the Supabase secret key to the browser.
- Do not upload real patient records, identifiable medical information or sensitive personal information to Gemini.
- Keep AI demo mode disabled unless conducting an authorised synthetic demonstration.
- AI-extracted data is not clinically verified.
- Medical records created through the demonstration confirmation workflow remain pending verification.
- The static frontend is a development interface only. It stores access tokens in session storage and is not a production-hardened client.
- Conduct privacy, security, clinical and regulatory reviews before any real healthcare deployment.

## 13. Current limitations

- The live Supabase AI persistence workflow has not been verified end to end.
- The 42 tests are offline tests and use mocks for external interactions.
- Secure document storage and retention controls are not implemented in the AI workflow.
- Prescription-item persistence from extracted medication data is not implemented.
- Production deployment requires further security, privacy, clinical and regulatory review.
