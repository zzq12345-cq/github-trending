import unittest
from unittest.mock import patch

from markdown_export import generate_markdown
import db


class SmokeBaselineTests(unittest.IsolatedAsyncioTestCase):
    def test_generate_markdown_with_empty_data(self):
        md = generate_markdown([], [], "2026-02-14 00:00:00")
        self.assertIn("# GitHub 一周热门项目报告", md)
        self.assertIn("生成时间：2026-02-14 00:00:00", md)
        self.assertIn("暂无相关项目", md)

    def test_generate_markdown_with_data(self):
        trending = [{
            "name": "owner/repo-a",
            "url": "https://github.com/owner/repo-a",
            "description": "desc-a",
            "language": "Python",
            "stars": 123,
            "forks": 10,
            "created_at": "2026-02-01",
        }]
        vibe = [{
            "name": "owner/repo-b",
            "url": "https://github.com/owner/repo-b",
            "description": "desc-b",
            "language": "TypeScript",
            "stars": 456,
            "forks": 20,
            "created_at": "2026-02-02",
            "matched_keyword": "claude code",
        }]
        md = generate_markdown(trending, vibe, "2026-02-14 00:00:00")
        self.assertIn("owner/repo-a", md)
        self.assertIn("owner/repo-b", md)
        self.assertIn("关键词: claude code", md)

    async def test_load_cache_no_data_returns_default_structure(self):
        with patch.object(db, "get_db") as mock_get_db:
            class FakeCursor:
                async def fetchone(self):
                    return None

            class FakeDB:
                async def execute(self, *_args, **_kwargs):
                    return FakeCursor()

            mock_get_db.return_value = FakeDB()
            data = await db.load_cache("not-exist")
            self.assertEqual(data["data"], [])
            self.assertEqual(data["updated_at"], "暂无数据")


if __name__ == "__main__":
    unittest.main()
