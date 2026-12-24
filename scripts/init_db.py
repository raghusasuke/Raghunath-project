from app.db.database import init_db, check_db
init_db()
print(check_db()[1])
