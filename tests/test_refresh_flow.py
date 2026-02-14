import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

import main


class RefreshFlowTests(unittest.TestCase):
    def test_manual_refresh_success_200(self):
        with patch.object(main, "refresh_data", new=AsyncMock(return_value=([], []))):
            with TestClient(main.app) as client:
                resp = client.post("/refresh")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "ok")

    def test_manual_refresh_conflict_409(self):
        with patch.object(main, "refresh_data", new=AsyncMock(side_effect=RuntimeError("refresh_in_progress"))):
            with TestClient(main.app) as client:
                resp = client.post("/refresh")
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json()["status"], "error")

    def test_manual_refresh_failure_500(self):
        with patch.object(main, "refresh_data", new=AsyncMock(side_effect=Exception("boom"))):
            with TestClient(main.app) as client:
                resp = client.post("/refresh")
        self.assertEqual(resp.status_code, 500)
        self.assertEqual(resp.json()["status"], "error")


class RefreshSingleFlightTests(unittest.IsolatedAsyncioTestCase):
    async def test_refresh_data_non_reentrant(self):
        hold = asyncio.Event()

        async def slow_trending(_limit=10):
            await hold.wait()
            return []

        async def fast_vibe(_limit=10):
            return []

        with patch.object(main, "fetch_trending", side_effect=slow_trending), \
             patch.object(main, "fetch_vibe_trending", side_effect=fast_vibe), \
             patch.object(main, "save_cache_batch", new=AsyncMock(return_value="2026-02-14 00:00:00")):

            first = asyncio.create_task(main.refresh_data())
            await asyncio.sleep(0.05)

            with self.assertRaises(RuntimeError) as ctx:
                await main.refresh_data()
            self.assertEqual(str(ctx.exception), "refresh_in_progress")

            hold.set()
            await first


if __name__ == "__main__":
    unittest.main()
