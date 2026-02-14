import unittest
from unittest.mock import patch

import db


class FakeCursor:
    async def fetchone(self):
        return None


class FakeDBSuccess:
    def __init__(self):
        self.exec_calls = []
        self.committed = False
        self.rolled_back = False

    async def execute(self, sql, params=None):
        self.exec_calls.append((sql, params))
        return FakeCursor()

    async def commit(self):
        self.committed = True

    async def rollback(self):
        self.rolled_back = True


class FakeDBFailure(FakeDBSuccess):
    async def execute(self, sql, params=None):
        self.exec_calls.append((sql, params))
        if params and params[0] == "vibe":
            raise RuntimeError("db write failed")
        return FakeCursor()


class CacheAtomicTests(unittest.IsolatedAsyncioTestCase):
    async def test_save_cache_batch_same_updated_at(self):
        fake_db = FakeDBSuccess()
        with patch.object(db, "get_db", return_value=fake_db):
            ts = await db.save_cache_batch({"trending": [{"id": 1}], "vibe": [{"id": 2}]}, "2026-02-14 12:00:00")

        self.assertEqual(ts, "2026-02-14 12:00:00")
        self.assertTrue(fake_db.committed)
        self.assertFalse(fake_db.rolled_back)

        insert_calls = [c for c in fake_db.exec_calls if "INSERT OR REPLACE" in c[0]]
        self.assertEqual(len(insert_calls), 2)
        self.assertEqual(insert_calls[0][1][2], "2026-02-14 12:00:00")
        self.assertEqual(insert_calls[1][1][2], "2026-02-14 12:00:00")

    async def test_save_cache_batch_rollback_on_failure(self):
        fake_db = FakeDBFailure()
        with patch.object(db, "get_db", return_value=fake_db):
            with self.assertRaises(RuntimeError):
                await db.save_cache_batch({"trending": [{"id": 1}], "vibe": [{"id": 2}]}, "2026-02-14 12:00:00")

        self.assertFalse(fake_db.committed)
        self.assertTrue(fake_db.rolled_back)


if __name__ == "__main__":
    unittest.main()
