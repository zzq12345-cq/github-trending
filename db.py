import aiosqlite
import json
import os
from datetime import datetime, timezone

DB_PATH = os.path.join(os.path.dirname(__file__), "data.db")

_db: aiosqlite.Connection | None = None


async def get_db() -> aiosqlite.Connection:
    """获取复用的数据库连接"""
    global _db
    if _db is None:
        _db = await aiosqlite.connect(DB_PATH)
    return _db


async def close_db():
    """关闭数据库连接"""
    global _db
    if _db is not None:
        await _db.close()
        _db = None


async def init_db():
    db = await get_db()
    await db.execute("""
        CREATE TABLE IF NOT EXISTS cache (
            key TEXT PRIMARY KEY,
            data TEXT NOT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    await db.commit()


def _utc_now_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


async def save_cache(key: str, data: list, updated_at: str | None = None):
    db = await get_db()
    ts = updated_at or _utc_now_str()
    await db.execute(
        "INSERT OR REPLACE INTO cache (key, data, updated_at) VALUES (?, ?, ?)",
        (key, json.dumps(data, ensure_ascii=False), ts),
    )
    await db.commit()


async def save_cache_batch(items: dict[str, list], updated_at: str | None = None) -> str:
    db = await get_db()
    ts = updated_at or _utc_now_str()
    try:
        await db.execute("BEGIN")
        for key, data in items.items():
            await db.execute(
                "INSERT OR REPLACE INTO cache (key, data, updated_at) VALUES (?, ?, ?)",
                (key, json.dumps(data, ensure_ascii=False), ts),
            )
        await db.commit()
        return ts
    except Exception:
        await db.rollback()
        raise


async def load_cache(key: str) -> dict:
    db = await get_db()
    cursor = await db.execute("SELECT data, updated_at FROM cache WHERE key = ?", (key,))
    row = await cursor.fetchone()
    if row:
        return {"data": json.loads(row[0]), "updated_at": row[1]}
    return {"data": [], "updated_at": "暂无数据"}
