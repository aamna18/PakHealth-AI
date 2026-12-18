-- PakHealth AI: indexes for healthcare modules.
-- Run in Supabase SQL Editor after reviewing the existing indexes.

CREATE INDEX IF NOT EXISTS idx_medical_records_patient_date
    ON public.medical_records (patient_id, record_date DESC);

CREATE INDEX IF NOT EXISTS idx_medical_records_patient_verification_layer
    ON public.medical_records (patient_id, verification_status, history_layer);

CREATE INDEX IF NOT EXISTS idx_vital_readings_patient_recorded
    ON public.vital_readings (patient_id, recorded_at DESC);

CREATE INDEX IF NOT EXISTS idx_allergies_patient_active
    ON public.allergies (patient_id, is_active);

CREATE INDEX IF NOT EXISTS idx_lab_results_patient_measured
    ON public.lab_results (patient_id, measured_at DESC);

CREATE INDEX IF NOT EXISTS idx_prescriptions_patient_created
    ON public.prescriptions (patient_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_prescription_items_prescription
    ON public.prescription_items (prescription_id);

CREATE INDEX IF NOT EXISTS idx_emergency_tokens_hash
    ON public.emergency_tokens (token_hash);

-- token_hash is a bearer-token digest and should be unique.
CREATE UNIQUE INDEX IF NOT EXISTS uq_emergency_tokens_token_hash
    ON public.emergency_tokens (token_hash);
