"""Read-only smoke check for local Supabase credentials and Data API access.

This script never prints credentials or returned incident data. It only reads
one row from the incidents table and makes no changes to Supabase resources.
"""

import os

from dotenv import load_dotenv
from supabase import create_client


def main() -> int:
    load_dotenv()

    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")
    missing = [name for name, value in (("SUPABASE_URL", url), ("SUPABASE_KEY", key)) if not value]
    if missing:
        print("Missing required environment variable(s): " + ", ".join(missing))
        print("Check that the project-root .env file defines them.")
        return 1

    print("Supabase credentials loaded (values hidden).")

    try:
        client = create_client(url, key)
        print("Supabase client initialized.")
    except Exception as exc:
        print(f"Supabase client initialization failed ({type(exc).__name__}).")
        print("Check the local URL and key values; the key was not displayed.")
        return 1

    try:
        # A minimal read-only request checks Data API connectivity and access.
        # Do not print response data, since incidents may contain private details.
        client.table("incidents").select("*").limit(1).execute()
    except Exception as exc:
        detail = str(exc).lower()
        permission_denied = any(
            marker in detail
            for marker in ("permission", "row-level security", "row level security", "rls", "unauthorized", "forbidden", "401", "403")
        )
        print(f"Supabase client initialized, but the read-only Data API check failed ({type(exc).__name__}).")
        if permission_denied:
            print("The request appears to lack permission to read incidents. Configure the intended access policy separately; this script does not change security settings.")
        else:
            print("Check Data API availability and the incidents table exposure. No database or security settings were changed.")
        return 1

    print("Supabase connection and read-only incidents access succeeded.")
    print("No incident data or API key was displayed, and no resources were changed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
