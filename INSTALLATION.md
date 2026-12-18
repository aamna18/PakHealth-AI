# PakHealth AI — Healthcare API Bundle

This bundle adds API support for medical records, vital readings, allergies, laboratory results, prescriptions, and time-limited emergency access. It is designed for the existing FastAPI/Supabase project and the exact table columns supplied in the conversation.

## 1. Copy the files

Extract this ZIP into your project root (`C:\Users\fatim\Desktop\PakHealth-AI`) so that the `backend` and `supabase` folders merge with the existing folders. The archive contains only new files:

- `backend/app/schemas/healthcare.py`
- `backend/app/services/healthcare_service.py`
- `backend/app/api/healthcare.py`
- `supabase/migrations/202612190002_healthcare_indexes.sql`

Do not replace existing authentication, patient, consent, or timeline files.

## 2. Register the router

Open `backend/app/main.py`. Add this import with the other API imports:

```python
from app.api.healthcare import router as healthcare_router
```

Then add this with the other `app.include_router(...)` statements:

```python
app.include_router(healthcare_router)
```

## 3. Apply the indexes

Review and run `supabase/migrations/202612190002_healthcare_indexes.sql` in Supabase SQL Editor. The migration adds indexes and a unique index on `emergency_tokens.token_hash`; it does not alter table columns.

## 4. Compile and start

From PowerShell:

```powershell
cd C:\Users\fatim\Desktop\PakHealth-AI\backend
python -m compileall app
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs` and look for the `Healthcare Records` tag.

## API routes added

### Medical records

- `POST /api/medical-records/me` — patient creates a pending record.
- `GET /api/medical-records/me` — patient lists own records, including pending.
- `POST /api/medical-records/patients/{patient_id}` — doctor with active consent creates a pending record.
- `GET /api/medical-records/patients/{patient_id}` — doctor reads verified records; verified general records are visible without consent, specific records require active consent.
- `POST /api/medical-records/{record_id}/verify` — doctor verifies a pending record for a patient with active consent. A doctor cannot verify a record they created.

### Vital readings

- `POST /api/vitals/me` — patient records own vital reading.
- `GET /api/vitals/me` — patient lists own readings.
- `POST /api/vitals/patients/{patient_id}` — doctor records a reading with active consent.
- `GET /api/vitals/patients/{patient_id}` — doctor lists readings with active consent.

### Allergies

- `POST /api/allergies/me` — patient adds an allergy.
- `GET /api/allergies/me` — patient lists own allergies.
- `POST /api/allergies/patients/{patient_id}` — doctor adds an allergy with active consent.
- `GET /api/allergies/patients/{patient_id}` — doctor lists allergies with active consent.
- `PATCH /api/allergies/{allergy_id}` — patient or consented doctor updates/deactivates an allergy.

### Lab results

- `POST /api/lab-results/me` — patient adds a result to one of their medical records.
- `GET /api/lab-results/me` — patient lists own results.
- `POST /api/lab-results/patients/{patient_id}` — doctor adds a result with active consent.
- `GET /api/lab-results/patients/{patient_id}` — doctor lists results with active consent.

A lab result must reference a medical record belonging to the same patient. Supply either `value_numeric` or `value_text`.

### Prescriptions

- `POST /api/prescriptions/patients/{patient_id}` — doctor creates a prescription for a consenting patient and adds one or more medicine items.
- `GET /api/prescriptions/me` — patient lists own prescriptions and medicine items.
- `GET /api/prescriptions/patients/{patient_id}` — doctor lists prescriptions with active consent.

A prescription must reference a verified medical record. New prescriptions are created with `status="pending"`. This bundle does not treat a prescription as clinically verified.

### Emergency access

- `POST /api/emergency/me/tokens` — patient creates a 5–60 minute token (15 minutes by default).
- `DELETE /api/emergency/me/tokens/{token_id}` — patient revokes a token.
- `POST /api/emergency/access` — authenticated doctor exchanges a valid token.

The raw emergency token is returned once; only its SHA-256 hash is stored. Successful access returns a minimum emergency summary (patient identity, active allergies and recent vital readings), records an audit event, and consumes the token by setting `revoked_at`.

## Important assumptions and limitations

1. `get_current_user` must return a profile dictionary/object with `id` and `role`, matching the existing project.
2. The backend uses the existing privileged Supabase client `supabase_admin`. Because that client bypasses RLS, the API authorization checks are essential. Never expose the service/secret key to the frontend.
3. Consent is required for doctors to read vitals, allergies, lab results and prescriptions. For medical records, verified general history remains visible without consent; specific history requires active consent.
4. Emergency tokens are one-time bearer credentials with a short expiry. The supplied table has no provider binding, emergency reason, or consumption timestamp. This API records access in `audit_logs` and consumes the token by setting `revoked_at`. Concurrent redemption must be made atomic in a database RPC/transaction before production use.
5. Database writes and audit-log writes are separate requests, not atomic transactions. Production deployment requires PostgreSQL RPC transactions, restrictive RLS policies, rate limiting, TLS, key rotation, and an independent security review.
6. This is a synthetic-data hackathon implementation scaffold, not a validated clinical system. Do not use real patient data until privacy, security, and clinical governance requirements have been reviewed.
