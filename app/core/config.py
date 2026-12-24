import os
from pathlib import Path
from dotenv import load_dotenv

def mongo_settings():
    # Existing environment variables take precedence over private dotenv files.
    load_dotenv(Path.cwd() / ".env")
    load_dotenv(Path.cwd() / "atlas-credentials.env")
    uri = os.getenv("MONGODB_URI")
    if not uri or not uri.startswith(("mongodb://", "mongodb+srv://")):
        raise RuntimeError("Set MONGODB_URI in your private environment (see README.md).")
    return uri, os.getenv("MONGODB_DATABASE") or "cybercrime_investigation"
