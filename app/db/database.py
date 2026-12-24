from sqlalchemy import create_engine, inspect, text
from sqlalchemy.dialects.postgresql import insert
from app.core.config import database_url
from app.db.models import Base, Role

# Blocks ordinary UPDATE/DELETE. A superuser or table owner can still disable it.
APPEND_ONLY = """
CREATE OR REPLACE FUNCTION audit_block() RETURNS trigger AS $$
BEGIN RAISE EXCEPTION 'audit_logs is append-only'; END $$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS audit_no_change ON audit_logs;
CREATE TRIGGER audit_no_change BEFORE UPDATE OR DELETE OR TRUNCATE ON audit_logs
FOR EACH STATEMENT EXECUTE FUNCTION audit_block();
"""

def engine():
    return create_engine(database_url(), connect_args={"connect_timeout": 3}, hide_parameters=True)

def init_db():
    eng = engine()
    with eng.begin() as c:
        Base.metadata.create_all(c)
        c.execute(text(APPEND_ONLY))
        for name in ("Administrator", "Investigating Officer"):
            c.execute(insert(Role).values(name=name).on_conflict_do_nothing())

def check_db() -> tuple[bool, str]:
    try:
        missing = set(Base.metadata.tables) - set(inspect(engine()).get_table_names())
    except Exception as exc:
        return False, f"Database unavailable ({type(exc).__name__}). See README.md."
    if missing:
        return False, f"{len(missing)} tables missing. Run: python -m scripts.init_db"
    return True, f"Database ready: {len(Base.metadata.tables)} tables."
