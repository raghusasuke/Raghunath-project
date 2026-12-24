import tests.mongo_fixture
import unittest
from datetime import date
from decimal import Decimal
import mongomock
from app.db.models import Role, User, Case, Bank, row
from scripts.migrate_postgres import copy_rows

class Migration(unittest.TestCase):
    def test_preserves_ids_roles_dates_and_decimals(self):
        target = mongomock.MongoClient()["migration_test"]
        target[Role].insert_one({"_id": 1, "name": "Administrator"})
        data = {
            Role: [{"id": 9, "name": "Administrator"}],
            User: [{"id": 42, "role_id": 9}],
            Case: [{"id": 50, "incident_date": date(2026, 1, 1)}],
            Bank: [{"id": 77, "debit": Decimal("1.23")}],
        }
        counts = copy_rows(lambda name: data.get(name, []), target, None)
        self.assertEqual(counts[User], 1)
        self.assertEqual(target[User].find_one()["_id"], 42)
        self.assertEqual(target[User].find_one()["role_id"], 1)
        self.assertEqual(row(target[Case].find_one()).incident_date, date(2026, 1, 1))
        self.assertEqual(row(target[Bank].find_one()).debit, Decimal("1.23"))
        self.assertEqual(target["_counters"].find_one({"_id": Bank})["value"], 77)
        with self.assertRaises(ValueError):
            copy_rows(lambda name: data.get(name, []), target, None)
