-- Align healthcare input constraints with supported API values.
ALTER TABLE public.allergies
DROP CONSTRAINT IF EXISTS allergies_severity_check;

ALTER TABLE public.allergies
ADD CONSTRAINT allergies_severity_check
CHECK (severity IN ('mild', 'moderate', 'severe', 'unknown'));

-- Consume an unexpired emergency token in one atomic statement. Concurrent
-- requests can update the same token only once.
CREATE OR REPLACE FUNCTION public.consume_emergency_token(
    p_token_hash TEXT
)
RETURNS TABLE (token_id UUID, patient_id UUID)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $function$
BEGIN
    RETURN QUERY
    UPDATE public.emergency_tokens AS token
    SET revoked_at = NOW()
    WHERE token.token_hash = p_token_hash
      AND token.revoked_at IS NULL
      AND token.expires_at > NOW()
    RETURNING token.id, token.patient_id;
END;
$function$;

REVOKE ALL ON FUNCTION public.consume_emergency_token(TEXT)
FROM PUBLIC, anon, authenticated;

GRANT EXECUTE ON FUNCTION public.consume_emergency_token(TEXT)
TO service_role;

COMMENT ON FUNCTION public.consume_emergency_token(TEXT)
IS 'Atomically consumes an unexpired one-time emergency access token.';
