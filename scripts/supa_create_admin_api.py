import os
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

# Reuse the shared Supabase client helper
from app.supabase_client import get_client

# Load env
load_dotenv()

ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@school.com")
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin1234")
ROLE = os.getenv("ADMIN_ROLE", "admin")


def main():
    sb = get_client()

    # Ensure table exists hint
    # If table doesn't exist or RLS forbids, this will raise or return error
    password_hash = generate_password_hash(ADMIN_PASSWORD)

    # Upsert admin by unique email; ensure unique(email) is defined in your schema
    payload = {
        "username": ADMIN_USERNAME,
        "email": ADMIN_EMAIL,
        "password_hash": password_hash,
        "role": ROLE,
        "is_active": True,
    }

    try:
        # Try to fetch existing
        existing = sb.table("users").select("id,email").eq("email", ADMIN_EMAIL).limit(1).execute()
        if existing.data:
            # Update password only, keep other fields intact unless desired
            user_id = existing.data[0]["id"]
            upd = sb.table("users").update({"password_hash": password_hash, "is_active": True}).eq("id", user_id).execute()
            print(f"[SUPA] Updated admin password for {ADMIN_EMAIL}. Rows: {len(upd.data) if getattr(upd, 'data', None) else 0}")
        else:
            res = sb.table("users").insert(payload).execute()
            print(f"[SUPA] Inserted admin {ADMIN_EMAIL}. Rows: {len(res.data) if getattr(res, 'data', None) else 0}")
    except Exception as e:
        # Helpful diagnostics
        print("[SUPA] Failed to upsert admin via API:", e)
        print("- Ensure table 'users' exists with columns: username,email,password_hash,role,is_active")
        print("- If using anon key, add an RLS policy to allow insert/update for your IP/session, or use SERVICE_ROLE_KEY in SUPABASE_KEY")
        raise


if __name__ == "__main__":
    main()
