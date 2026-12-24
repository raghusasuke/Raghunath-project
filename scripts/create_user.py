import getpass
from app.core.auth import create_user, ADMIN, OFFICER

name = input("Username: ")
role = ADMIN if input("Administrator? (y/N): ").lower() == "y" else OFFICER
password = getpass.getpass("Password (min 10 characters): ")
if password != getpass.getpass("Repeat password: "):
    raise SystemExit("Passwords do not match.")
try:
    create_user(name, password, role)
except ValueError as exc:
    raise SystemExit(str(exc))
print("User created.")
