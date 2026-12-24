from app.db.database import init_db, check_db

def main():
    try:
        init_db()
        ok, message = check_db()
        if not ok:
            raise SystemExit(message)
        print(message)
    except Exception as exc:
        raise SystemExit(f"Database setup failed ({type(exc).__name__}). Check Atlas settings and README.md.") from None

if __name__ == "__main__":
    main()
