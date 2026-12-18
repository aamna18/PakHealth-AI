-- ==========================================================
-- PakHealth AI
-- Initial Database Schema
-- Migration: 202612190001
-- ==========================================================

-- 1. USER PROFILES
CREATE TABLE IF NOT EXISTS public.profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (
        role IN ('patient', 'doctor', 'paramedic', 'admin')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. PATIENTS
CREATE TABLE IF NOT EXISTS public.patients (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    profile_id UUID UNIQUE NOT NULL
        REFERENCES public.profiles(id) ON DELETE RESTRICT,
    cnic_lookup_hash TEXT UNIQUE NOT NULL,
    cnic_last4 CHAR(4) NOT NULL
        CHECK (cnic_last4 ~ '^[0-9]{4}$'),
    blood_group TEXT CHECK (
        blood_group IN (
            'A+', 'A-', 'B+', 'B-',
            'AB+', 'AB-', 'O+', 'O-'
        )
    ),
    date_of_birth DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. MEDICAL RECORDS
CREATE TABLE IF NOT EXISTS public.medical_records (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL
        REFERENCES public.patients(id) ON DELETE CASCADE,
    history_layer TEXT NOT NULL CHECK (
        history_layer IN ('general', 'specific')
    ),
    record_category TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT,
    record_data JSONB NOT NULL DEFAULT '{}'::JSONB,
    source_type TEXT NOT NULL DEFAULT 'manual' CHECK (
        source_type IN (
            'manual', 'prescription_scan',
            'lab_scan', 'import'
        )
    ),
    source_document_path TEXT,
    verification_status TEXT NOT NULL DEFAULT 'pending' CHECK (
        verification_status IN (
            'pending', 'verified', 'rejected'
        )
    ),
    created_by UUID REFERENCES public.profiles(id),
    verified_by UUID REFERENCES public.profiles(id),
    verified_at TIMESTAMPTZ,
    record_date TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. VITAL READINGS
CREATE TABLE IF NOT EXISTS public.vital_readings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL
        REFERENCES public.patients(id) ON DELETE CASCADE,
    medical_record_id UUID
        REFERENCES public.medical_records(id) ON DELETE SET NULL,
    reading_type TEXT NOT NULL CHECK (
        reading_type IN (
            'bp_systolic', 'bp_diastolic',
            'blood_glucose', 'temperature',
            'pulse', 'spo2', 'weight'
        )
    ),
    value NUMERIC NOT NULL,
    unit TEXT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 5. ALLERGIES
CREATE TABLE IF NOT EXISTS public.allergies (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL
        REFERENCES public.patients(id) ON DELETE CASCADE,
    allergen TEXT NOT NULL,
    reaction TEXT,
    severity TEXT NOT NULL CHECK (
        severity IN ('mild', 'moderate', 'severe')
    ),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 6. PRESCRIPTIONS
CREATE TABLE IF NOT EXISTS public.prescriptions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL
        REFERENCES public.patients(id) ON DELETE CASCADE,
    medical_record_id UUID UNIQUE NOT NULL
        REFERENCES public.medical_records(id) ON DELETE CASCADE,
    uploaded_by UUID REFERENCES public.profiles(id),
    document_path TEXT,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (
        status IN ('pending', 'verified', 'rejected')
    ),
    verified_by UUID REFERENCES public.profiles(id),
    verified_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 7. PRESCRIPTION ITEMS
CREATE TABLE IF NOT EXISTS public.prescription_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    prescription_id UUID NOT NULL
        REFERENCES public.prescriptions(id) ON DELETE CASCADE,
    medicine_name TEXT NOT NULL,
    active_ingredient TEXT,
    strength TEXT,
    dosage TEXT,
    route TEXT,
    frequency TEXT,
    duration TEXT,
    instructions TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 8. LAB RESULTS
CREATE TABLE IF NOT EXISTS public.lab_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL
        REFERENCES public.patients(id) ON DELETE CASCADE,
    medical_record_id UUID NOT NULL
        REFERENCES public.medical_records(id) ON DELETE CASCADE,
    test_name TEXT NOT NULL,
    value_numeric NUMERIC,
    value_text TEXT,
    unit TEXT,
    reference_range JSONB DEFAULT '{}'::JSONB,
    is_abnormal BOOLEAN,
    measured_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (
        value_numeric IS NOT NULL OR value_text IS NOT NULL
    )
);

-- 9. DOCTOR-PATIENT CONSENTS
CREATE TABLE IF NOT EXISTS public.doctor_patient_consents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL
        REFERENCES public.patients(id) ON DELETE CASCADE,
    doctor_profile_id UUID NOT NULL
        REFERENCES public.profiles(id) ON DELETE CASCADE,
    specific_history_access BOOLEAN NOT NULL DEFAULT FALSE,
    granted_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (patient_id, doctor_profile_id)
);

-- 10. EMERGENCY QR TOKENS
CREATE TABLE IF NOT EXISTS public.emergency_tokens (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL
        REFERENCES public.patients(id) ON DELETE CASCADE,
    token_hash TEXT UNIQUE NOT NULL,
    expires_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 11. SAFETY ALERTS
CREATE TABLE IF NOT EXISTS public.safety_alerts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL
        REFERENCES public.patients(id) ON DELETE CASCADE,
    medical_record_id UUID
        REFERENCES public.medical_records(id) ON DELETE SET NULL,
    alert_type TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (
        severity IN ('info', 'low', 'medium', 'high', 'critical')
    ),
    message TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open' CHECK (
        status IN ('open', 'acknowledged', 'resolved')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 12. AUDIT LOGS
CREATE TABLE IF NOT EXISTS public.audit_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID REFERENCES public.patients(id),
    actor_profile_id UUID REFERENCES public.profiles(id),
    action TEXT NOT NULL,
    resource_type TEXT NOT NULL,
    resource_id UUID,
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ==========================================================
-- INDEXES
-- ==========================================================

CREATE INDEX IF NOT EXISTS idx_medical_records_patient_date
ON public.medical_records(patient_id, record_date DESC);

CREATE INDEX IF NOT EXISTS idx_medical_records_layer
ON public.medical_records(patient_id, history_layer);

CREATE INDEX IF NOT EXISTS idx_vital_readings_patient_date
ON public.vital_readings(patient_id, recorded_at DESC);

CREATE INDEX IF NOT EXISTS idx_allergies_patient
ON public.allergies(patient_id, is_active);

CREATE INDEX IF NOT EXISTS idx_lab_results_patient_date
ON public.lab_results(patient_id, measured_at DESC);

CREATE INDEX IF NOT EXISTS idx_consents_patient_doctor
ON public.doctor_patient_consents(patient_id, doctor_profile_id);

CREATE INDEX IF NOT EXISTS idx_safety_alerts_patient
ON public.safety_alerts(patient_id, status);

-- ==========================================================
-- SECURITY: ROW LEVEL SECURITY
-- Backend-only data access for the MVP.
-- ==========================================================

ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.patients ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.medical_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.vital_readings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.allergies ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.prescriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.prescription_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.lab_results ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.doctor_patient_consents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.emergency_tokens ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.safety_alerts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;

-- Prevent direct browser access to sensitive medical tables.
REVOKE ALL ON TABLE
    public.profiles,
    public.patients,
    public.medical_records,
    public.vital_readings,
    public.allergies,
    public.prescriptions,
    public.prescription_items,
    public.lab_results,
    public.doctor_patient_consents,
    public.emergency_tokens,
    public.safety_alerts,
    public.audit_logs
FROM anon, authenticated;

-- Backend privileged role only.
GRANT ALL PRIVILEGES ON TABLE
    public.profiles,
    public.patients,
    public.medical_records,
    public.vital_readings,
    public.allergies,
    public.prescriptions,
    public.prescription_items,
    public.lab_results,
    public.doctor_patient_consents,
    public.emergency_tokens,
    public.safety_alerts,
    public.audit_logs
TO service_role;
