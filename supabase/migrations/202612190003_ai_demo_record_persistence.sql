-- PakHealth AI: Atomic synthetic AI report persistence
-- Migration: 202612190003

-- Only explicitly designated synthetic accounts may use this function.
ALTER TABLE public.profiles
ADD COLUMN IF NOT EXISTS is_demo BOOLEAN NOT NULL DEFAULT FALSE;


CREATE OR REPLACE FUNCTION public.save_confirmed_ai_demo_report(
    p_actor_profile_id UUID,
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
    v_record_id UUID;
    v_record_date TIMESTAMPTZ;
    v_history_layer TEXT;
    v_source_type TEXT;
    v_record_data JSONB;
    v_record public.medical_records%ROWTYPE;

    v_item JSONB;
    v_numeric NUMERIC;
    v_text TEXT;
    v_lab public.lab_results%ROWTYPE;
    v_lab_rows JSONB := '[]'::JSONB;
    v_count INTEGER := 0;

BEGIN

    -- 1. Validate actor and resolve the patient from the database.
    IF p_actor_profile_id IS NULL THEN
        RAISE EXCEPTION 'Actor profile is required.'
            USING ERRCODE = '22023';
    END IF;

    SELECT pa.id
    INTO v_patient_id
    FROM public.patients pa
    INNER JOIN public.profiles pr ON pr.id = pa.profile_id
    WHERE pr.id = p_actor_profile_id
      AND pr.role = 'patient'
      AND pr.is_demo = TRUE;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Only designated synthetic demo patient accounts are permitted.'
            USING ERRCODE = '42501';
    END IF;

    -- 2. Validate incoming JSON.
    IF jsonb_typeof(p_record) IS DISTINCT FROM 'object' THEN
        RAISE EXCEPTION 'Medical record payload must be an object.'
            USING ERRCODE = '22023';
    END IF;

    IF jsonb_typeof(p_lab_results) IS DISTINCT FROM 'array' THEN
        RAISE EXCEPTION 'Laboratory results must be an array.'
            USING ERRCODE = '22023';
    END IF;

    IF jsonb_array_length(p_lab_results) > 100 THEN
        RAISE EXCEPTION 'A maximum of 100 laboratory results is permitted.'
            USING ERRCODE = '22023';
    END IF;

    v_history_layer := p_record->>'history_layer';
    v_source_type := p_record->>'source_type';

    IF v_history_layer NOT IN ('general', 'specific') THEN
        RAISE EXCEPTION 'Invalid medical history layer.'
            USING ERRCODE = '22023';
    END IF;

    IF v_source_type NOT IN (
        'manual', 'prescription_scan', 'lab_scan', 'import'
    ) THEN
        RAISE EXCEPTION 'Invalid medical record source type.'
            USING ERRCODE = '22023';
    END IF;

    IF length(trim(coalesce(p_record->>'title', ''))) NOT BETWEEN 2 AND 200 THEN
        RAISE EXCEPTION 'Invalid medical record title.'
            USING ERRCODE = '22023';
    END IF;

    IF length(trim(coalesce(p_record->>'record_category', ''))) NOT BETWEEN 2 AND 80 THEN
        RAISE EXCEPTION 'Invalid medical record category.'
            USING ERRCODE = '22023';
    END IF;

    v_record_data := coalesce(
        p_record->'record_data',
        '{}'::JSONB
    );

    IF jsonb_typeof(v_record_data) IS DISTINCT FROM 'object' THEN
        RAISE EXCEPTION 'record_data must be a JSON object.'
            USING ERRCODE = '22023';
    END IF;

    -- These fields are set by the database, not trusted from the client.
    v_record_data := v_record_data || jsonb_build_object(
        'synthetic_demo', TRUE,
        'review_status', 'patient_confirmed'
    );

    v_record_date := NULLIF(
        p_record->>'record_date', ''
    )::TIMESTAMPTZ;

    -- 3. Create the medical record as pending verification.
    IF v_record_date IS NULL THEN

        INSERT INTO public.medical_records (
            patient_id,
            history_layer,
            record_category,
            title,
            description,
            record_data,
            source_type,
            verification_status,
            created_by
        )
        VALUES (
            v_patient_id,
            v_history_layer,
            trim(p_record->>'record_category'),
            trim(p_record->>'title'),
            p_record->>'description',
            v_record_data,
            v_source_type,
            'pending',
            p_actor_profile_id
        )
        RETURNING * INTO v_record;

    ELSE

        INSERT INTO public.medical_records (
            patient_id,
            history_layer,
            record_category,
            title,
            description,
            record_data,
            source_type,
            verification_status,
            created_by,
            record_date
        )
        VALUES (
            v_patient_id,
            v_history_layer,
            trim(p_record->>'record_category'),
            trim(p_record->>'title'),
            p_record->>'description',
            v_record_data,
            v_source_type,
            'pending',
            p_actor_profile_id,
            v_record_date
        )
        RETURNING * INTO v_record;

    END IF;

    v_record_id := v_record.id;

    -- 4. Insert all laboratory results against the new record.
    FOR v_item IN
        SELECT value
        FROM jsonb_array_elements(p_lab_results)
    LOOP

        IF jsonb_typeof(v_item) IS DISTINCT FROM 'object' THEN
            RAISE EXCEPTION 'Each laboratory result must be an object.'
                USING ERRCODE = '22023';
        END IF;

        IF length(trim(coalesce(v_item->>'test_name', '')))
            NOT BETWEEN 2 AND 200 THEN
            RAISE EXCEPTION 'Invalid laboratory test name.'
                USING ERRCODE = '22023';
        END IF;

        v_numeric := NULLIF(
            v_item->>'value_numeric', ''
        )::NUMERIC;

        v_text := NULLIF(
            trim(v_item->>'value_text'), ''
        );

        IF (v_numeric IS NULL AND v_text IS NULL)
           OR (v_numeric IS NOT NULL AND v_text IS NOT NULL) THEN
            RAISE EXCEPTION 'Provide exactly one laboratory result value.'
                USING ERRCODE = '22023';
        END IF;

        IF v_text IS NOT NULL AND length(v_text) > 1000 THEN
            RAISE EXCEPTION 'Laboratory text result is too long.'
                USING ERRCODE = '22023';
        END IF;

        IF length(coalesce(v_item->>'unit', '')) > 40 THEN
            RAISE EXCEPTION 'Laboratory unit is too long.'
                USING ERRCODE = '22023';
        END IF;

        IF jsonb_typeof(
            coalesce(v_item->'reference_range', '{}'::JSONB)
        ) IS DISTINCT FROM 'object' THEN
            RAISE EXCEPTION 'Reference range must be a JSON object.'
                USING ERRCODE = '22023';
        END IF;

        INSERT INTO public.lab_results (
            patient_id,
            medical_record_id,
            test_name,
            value_numeric,
            value_text,
            unit,
            reference_range,
            is_abnormal
        )
        VALUES (
            v_patient_id,
            v_record_id,
            trim(v_item->>'test_name'),
            v_numeric,
            v_text,
            NULLIF(v_item->>'unit', ''),
            coalesce(v_item->'reference_range', '{}'::JSONB),
            NULL
        )
        RETURNING * INTO v_lab;

        v_lab_rows := v_lab_rows || jsonb_build_array(
            to_jsonb(v_lab)
        );

        v_count := v_count + 1;

    END LOOP;

    -- 5. Write an audit entry in the same transaction.
    INSERT INTO public.audit_logs (
        patient_id,
        actor_profile_id,
        action,
        resource_type,
        resource_id,
        metadata
    )
    VALUES (
        v_patient_id,
        p_actor_profile_id,
        'ai_demo_medical_record_confirmed',
        'medical_record',
        v_record_id,
        jsonb_build_object(
            'synthetic_demo', TRUE,
            'lab_result_count', v_count,
            'verification_status', 'pending'
        )
    );

    -- 6. Return inserted records.
    RETURN jsonb_build_object(
        'status', 'saved',
        'synthetic_demo', TRUE,
        'verification_status', 'pending',
        'medical_record', to_jsonb(v_record),
        'lab_results', v_lab_rows
    );

END;
$function$;


-- Restrict function execution to the backend service role.
REVOKE ALL ON FUNCTION
public.save_confirmed_ai_demo_report(UUID, JSONB, JSONB)
FROM PUBLIC;

REVOKE ALL ON FUNCTION
public.save_confirmed_ai_demo_report(UUID, JSONB, JSONB)
FROM anon, authenticated;

GRANT EXECUTE ON FUNCTION
public.save_confirmed_ai_demo_report(UUID, JSONB, JSONB)
TO service_role;

COMMENT ON FUNCTION
public.save_confirmed_ai_demo_report(UUID, JSONB, JSONB)
IS 'Atomically saves patient-confirmed synthetic demo medical records, laboratory results and audit entry.';
