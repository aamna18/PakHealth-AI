-- PakHealth AI: Secure, single-use synthetic report drafts
-- Migration: 202612190004

CREATE TABLE IF NOT EXISTS public.ai_demo_report_drafts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL
        REFERENCES public.patients(id) ON DELETE CASCADE,
    extraction JSONB NOT NULL
        CHECK (jsonb_typeof(extraction) = 'object'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL DEFAULT (NOW() + INTERVAL '30 minutes'),
    consumed_at TIMESTAMPTZ,
    CHECK (expires_at > created_at)
);

CREATE INDEX IF NOT EXISTS idx_ai_demo_drafts_patient
ON public.ai_demo_report_drafts(patient_id, expires_at)
WHERE consumed_at IS NULL;

ALTER TABLE public.ai_demo_report_drafts ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.ai_demo_report_drafts
FROM PUBLIC, anon, authenticated;

GRANT ALL PRIVILEGES ON TABLE public.ai_demo_report_drafts
TO service_role;


-- Prevent direct execution of the earlier persistence function.
REVOKE ALL ON FUNCTION
public.save_confirmed_ai_demo_report(UUID, JSONB, JSONB)
FROM service_role;


-- New function: validate and consume a linked draft, then save atomically.
CREATE OR REPLACE FUNCTION public.confirm_ai_demo_report(
    p_actor_profile_id UUID,
    p_draft_id UUID,
    p_record JSONB,
    p_lab_results JSONB
)
RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $function$

DECLARE
    v_patient_id UUID;
    v_extraction JSONB;
    v_record JSONB;
    v_result JSONB;

BEGIN

    -- Confirm the authenticated actor is a designated demo patient.
    SELECT pa.id
    INTO v_patient_id
    FROM public.patients pa
    INNER JOIN public.profiles pr ON pr.id = pa.profile_id
    WHERE pr.id = p_actor_profile_id
      AND pr.role = 'patient'
      AND pr.is_demo = TRUE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Demo patient account not authorised.'
            USING ERRCODE = '42501';
    END IF;

    -- Lock and validate the draft. It must belong to this patient,
    -- remain unexpired and have no previous confirmation.
    SELECT d.extraction
    INTO v_extraction
    FROM public.ai_demo_report_drafts d
    WHERE d.id = p_draft_id
      AND d.patient_id = v_patient_id
      AND d.consumed_at IS NULL
      AND d.expires_at > NOW()
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Draft is invalid, expired or already consumed.'
            USING ERRCODE = '22023';
    END IF;

    IF jsonb_typeof(p_record) IS DISTINCT FROM 'object' THEN
        RAISE EXCEPTION 'Invalid medical record payload.'
            USING ERRCODE = '22023';
    END IF;

    -- Preserve the original server-side extraction alongside the review.
    v_record := p_record ||
        jsonb_build_object(
            'record_data',
            coalesce(p_record->'record_data', '{}'::JSONB) ||
            jsonb_build_object(
                'original_extraction', v_extraction,
                'synthetic_demo', TRUE
            )
        );

    -- Existing function creates the medical record, laboratory results
    -- and audit entry in one transaction.
    v_result := public.save_confirmed_ai_demo_report(
        p_actor_profile_id,
        v_record,
        p_lab_results
    );

    -- Consume the draft only after successful persistence.
    UPDATE public.ai_demo_report_drafts
    SET consumed_at = NOW()
    WHERE id = p_draft_id;

    RETURN v_result;

END;
$function$;


REVOKE ALL ON FUNCTION
public.confirm_ai_demo_report(UUID, UUID, JSONB, JSONB)
FROM PUBLIC, anon, authenticated;

GRANT EXECUTE ON FUNCTION
public.confirm_ai_demo_report(UUID, UUID, JSONB, JSONB)
TO service_role;

COMMENT ON FUNCTION
public.confirm_ai_demo_report(UUID, UUID, JSONB, JSONB)
IS 'Validates a single-use synthetic report draft and atomically saves patient-confirmed demo data.';
