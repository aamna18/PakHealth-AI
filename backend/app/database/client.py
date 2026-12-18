from supabase import Client, create_client

from app.core.config import settings


# Privileged database client.
# This client must remain exclusively on the backend.
supabase_admin: Client = create_client(
    settings.supabase_url,
    settings.supabase_secret_key.get_secret_value(),
)
