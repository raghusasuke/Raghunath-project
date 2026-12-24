from app.db.database import init_db
init_db()
import scripts.create_user  # noqa: F401  prompts for the first account
