import os

def database_url() -> str:
    url = os.getenv("AICW_DATABASE_URL")
    if not url:
        raise RuntimeError("AICW_DATABASE_URL is not set (see README.md).")
    return url
