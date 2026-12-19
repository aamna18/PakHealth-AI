# PakHealth AI

AI-powered digital healthcare platform developed as a hackathon project.

The current repository provides a Python FastAPI backend, Supabase PostgreSQL integration, healthcare record APIs and a synthetic-data AI demonstration module.

## Project status

This is a development prototype, not a production-ready clinical system.

- Backend and database implementation are included.
- AI report extraction and review workflow is implemented.
- Automated tests are included.
- Live AI report persistence has not yet been verified end to end.
- A lightweight, dependency-free frontend is included for patient and consent-based doctor workflows.

## Technology stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI |
| Database | Supabase PostgreSQL |
| Authentication | Supabase Auth |
| AI prototype | Google Gemini |
| Validation | Pydantic |
| Testing | Pytest |

## Repository structure

```text
PakHealth-AI/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── database/
│   │   ├── schemas/
│   │   └── services/
│   ├── tests/
│   ├── requirements.txt
│   ├── .env.example
│   └── AI_MODULES.md
├── frontend/
├── docs/
├── supabase/
│   └── migrations/
├── .gitignore
├── README.md
└── INSTALLATION.md
```

## Quick start (Windows PowerShell)

Clone the repository:

```powershell
git clone https://github.com/aamna18/PakHealth-AI.git
cd PakHealth-AI
```

Create and activate the Python environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install backend dependencies:

```powershell
python -m pip install --upgrade pip
pip install -r backend/requirements.txt
```

Create the local environment file:

```powershell
Copy-Item backend/.env.example backend/.env
notepad backend/.env
```

Configure your own Supabase credentials before starting the backend.

Follow [INSTALLATION.md](INSTALLATION.md) for the complete setup, database migrations and test instructions.

## Start the backend

From the repository root:

```powershell
python -m uvicorn app.main:app --reload --app-dir backend
```

API documentation:

- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- Health: http://127.0.0.1:8000/health

## Run automated tests

From the repository root:

```powershell
$env:PYTHONPATH = (Resolve-Path .\backend).Path
python -m pytest .\backend\tests -v
```

The current offline test result is 42 passed. These tests use mocked external services and do not establish live Supabase or Gemini integration.

## Database setup

Create a Supabase project and apply the SQL migrations in numerical order:

1. `202612190001_initial_schema.sql`
2. `202612190002_healthcare_indexes.sql`
3. `202612190003_ai_demo_record_persistence.sql`
4. `202612190004_ai_demo_report_drafts.sql`
5. `202612190005_healthcare_schema_fixes.sql`

See [INSTALLATION.md](INSTALLATION.md) for details.

## AI and healthcare data restrictions

The Gemini integration is for synthetic development and demonstration data only.

- Do not upload real patient reports or identifiable health information to Gemini.
- AI routes require authentication and AI demo mode.
- Report extraction and persistence require a separately designated synthetic demo patient account.
- Confirmed demonstration records remain pending verification.
- AI-generated information must not be treated as verified clinical information.

See [backend/AI_MODULES.md](backend/AI_MODULES.md) for the AI architecture and workflow.

## Environment and secrets

- Copy `backend/.env.example` to `backend/.env`.
- Use your own Supabase and Gemini credentials.
- Never commit `.env` files, service-role keys or API secrets.
- Never expose the Supabase secret key in frontend code.

## Start the frontend

The static frontend has no Node.js dependencies. In a separate PowerShell window, run from the repository root:

```powershell
python -m http.server 5173 --directory frontend
```

Open http://127.0.0.1:5173 and set the API server URL if your backend is not at `http://127.0.0.1:8000`. The included interface supports patient registration/login, record viewing and creation, doctor consent management, synthetic report extraction/review/confirmation, history summaries and assistant requests. Doctor accounts can view timelines and use a patient-issued emergency token.

The frontend stores the access and refresh tokens in session storage and clears them on logout. Use it only over a trusted local/development connection; production deployment requires a reviewed hosting and session-security design.

## Contribution workflow

1. Pull the latest changes from `main`.
2. Create a feature branch for substantial changes.
3. Install dependencies and configure your local environment.
4. Run the automated tests.
5. Commit only source code, migrations, documentation and safe test fixtures.
6. Never commit local credentials or generated environments.
