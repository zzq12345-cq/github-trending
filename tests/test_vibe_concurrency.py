import asyncio
import unittest
from unittest.mock import patch

import github_api


class VibeConcurrencyTests(unittest.IsolatedAsyncioTestCase):
    async def test_fetch_vibe_trending_respects_concurrency_limit(self):
        current = 0
        peak = 0
        lock = asyncio.Lock()

        async def fake_search(_client, kw, _since):
            nonlocal current, peak
            async with lock:
                current += 1
                if current > peak:
                    peak = current
            await asyncio.sleep(0.02)
            async with lock:
                current -= 1
            return [
                (kw, {
                    "id": hash(kw),
                    "full_name": f"owner/{kw.replace(' ', '-')}",
                    "html_url": "https://github.com/owner/repo",
                    "description": "desc",
                    "language": "Python",
                    "stargazers_count": 10,
                    "forks_count": 1,
                    "updated_at": "2026-02-14T00:00:00Z",
                    "created_at": "2026-02-10T00:00:00Z",
                })
            ]

        class FakeClient:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *_):
                return False

        with patch.object(github_api, "VIBE_KEYWORDS", [f"kw{i}" for i in range(10)]), \
             patch.dict("os.environ", {"VIBE_FETCH_CONCURRENCY": "2"}, clear=False), \
             patch.object(github_api.httpx, "AsyncClient", return_value=FakeClient()), \
             patch.object(github_api, "_search_keyword", side_effect=fake_search):
            data = await github_api.fetch_vibe_trending(10)

        self.assertLessEqual(peak, 2)
        self.assertTrue(len(data) > 0)


if __name__ == "__main__":
    unittest.main()
