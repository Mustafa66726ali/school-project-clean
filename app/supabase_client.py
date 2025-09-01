import os
from typing import Optional

from dotenv import load_dotenv

try:
    # supabase-py v2
    from supabase import create_client, Client
except Exception as e:
    # Provide a clear error if the package is missing
    raise ImportError(
        "supabase package is not installed. Install with: pip install supabase"
    ) from e

# Load environment variables from .env (safe for local only)
load_dotenv()

_SUPABASE_URL: Optional[str] = os.getenv("SUPABASE_URL")
_SUPABASE_KEY: Optional[str] = os.getenv("SUPABASE_KEY")
_client: Optional[Client] = None


def get_client() -> Client:
    """Get a singleton Supabase client using SUPABASE_URL and SUPABASE_KEY from env.

    Raises:
        RuntimeError: If the required env vars are missing.
    """
    global _client
    if _client is None:
        if not _SUPABASE_URL or not _SUPABASE_KEY:
            raise RuntimeError(
                "Missing SUPABASE_URL or SUPABASE_KEY. Set them in your .env file."
            )
        _client = create_client(_SUPABASE_URL, _SUPABASE_KEY)
    return _client


# Quick examples (for reference):
# from app.supabase_client import get_client
# sb = get_client()
# Read rows: sb.table("my_table").select("*").limit(10).execute()
# Insert row: sb.table("my_table").insert({"name": "Alice"}).execute()
