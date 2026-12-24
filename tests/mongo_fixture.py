"""Explicitly inject an isolated mock database; never connect tests to production."""
from contextlib import contextmanager
from unittest.mock import patch
import mongomock
from app.db import database as persistence

client = mongomock.MongoClient(tz_aware=True)
db = client["aicw_test"]

@contextmanager
def mock_write():
    # mongomock does not implement server sessions/transactions.
    yield persistence.Store(db)

patches = (patch.object(persistence, "database", return_value=db),
           patch.object(persistence, "write", mock_write))
# Services import write directly, so import them only after the patch is started.
for p in patches:
    p.start()
