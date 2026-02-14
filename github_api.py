import asyncio
import httpx
import logging
import os
from datetime import datetime, timedelta, timezone

logger = logging.getLogger(__name__)

GITHUB_API = "https://api.github.com/search/repositories"

VIBE_KEYWORDS = [
    "vibe coding", "vibe-coding", "vibecoding",
    "claude code", "claude-code",
    "agentic coding", "ai coding assistant",
    "cursor ai", "copilot alternative",
    "ai pair programming", "llm coding",
]


def _vibe_fetch_concurrency() -> int:
    raw = os.getenv("VIBE_FETCH_CONCURRENCY", "3")
    try:
        value = int(raw)
        return value if value > 0 else 3
    except ValueError:
        return 3


def _headers() -> dict:
    h = {"Accept": "application/vnd.github.v3+json"}
    token = os.getenv("GITHUB_TOKEN", "")
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _one_week_ago() -> str:
    return (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")


async def fetch_trending(limit: int = 10) -> list[dict]:
    """全站一周 Star 增长 Top N"""
    params = {
        "q": f"created:>{_one_week_ago()}",
        "sort": "stars",
        "order": "desc",
        "per_page": limit,
    }
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(GITHUB_API, params=params, headers=_headers())
        resp.raise_for_status()
        return [_extract(item) for item in resp.json().get("items", [])[:limit]]


async def _search_keyword(client: httpx.AsyncClient, kw: str, since: str) -> list[tuple[str, dict]]:
    """搜索单个关键词，返回 (keyword, item) 列表"""
    params = {
        "q": f"{kw} created:>{since}",
        "sort": "stars",
        "order": "desc",
        "per_page": 5,
    }
    try:
        resp = await client.get(GITHUB_API, params=params, headers=_headers())
        resp.raise_for_status()
        return [(kw, item) for item in resp.json().get("items", [])]
    except Exception as e:
        logger.warning("关键词 '%s' 搜索失败: %s", kw, e)
        return []


async def fetch_vibe_trending(limit: int = 10) -> list[dict]:
    """vibe coding / Claude Code 相关一周热门（并发请求）"""
    since = _one_week_ago()
    all_repos: dict[int, dict] = {}
    sem = asyncio.Semaphore(_vibe_fetch_concurrency())

    async def _search_with_limit(client: httpx.AsyncClient, kw: str, since_date: str) -> list[tuple[str, dict]]:
        async with sem:
            return await _search_keyword(client, kw, since_date)

    async with httpx.AsyncClient(timeout=30) as client:
        tasks = [_search_with_limit(client, kw, since) for kw in VIBE_KEYWORDS]
        results = await asyncio.gather(*tasks)

        for pairs in results:
            for kw, item in pairs:
                repo_id = item["id"]
                if repo_id not in all_repos:
                    all_repos[repo_id] = _extract(item)
                    all_repos[repo_id]["matched_keyword"] = kw

    return sorted(all_repos.values(), key=lambda x: x["stars"], reverse=True)[:limit]


def _extract(item: dict) -> dict:
    return {
        "name": item["full_name"],
        "url": item["html_url"],
        "description": item.get("description") or "",
        "language": item.get("language") or "N/A",
        "stars": item["stargazers_count"],
        "forks": item["forks_count"],
        "updated_at": item["updated_at"][:10],
        "created_at": item["created_at"][:10],
    }
