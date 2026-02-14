import asyncio
import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from dotenv import load_dotenv
import logging
import os

from github_api import fetch_trending, fetch_vibe_trending
from db import init_db, load_cache, close_db, save_cache_batch
from markdown_export import generate_markdown

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

templates = Jinja2Templates(directory="templates")
scheduler = AsyncIOScheduler()
refresh_state_lock = asyncio.Lock()
refresh_in_progress = False


async def refresh_data():
    """抓取数据并写入缓存"""
    global refresh_in_progress

    async with refresh_state_lock:
        if refresh_in_progress:
            raise RuntimeError("refresh_in_progress")
        refresh_in_progress = True

    started_at = time.perf_counter()
    logger.info("refresh_start")

    try:
        trending = await fetch_trending(10)
        vibe = await fetch_vibe_trending(10)
        updated_at = await save_cache_batch({"trending": trending, "vibe": vibe})
        cost_ms = int((time.perf_counter() - started_at) * 1000)
        logger.info(
            "refresh_success duration_ms=%d trending=%d vibe=%d updated_at=%s",
            cost_ms,
            len(trending),
            len(vibe),
            updated_at,
        )
        return trending, vibe
    except Exception as e:
        cost_ms = int((time.perf_counter() - started_at) * 1000)
        logger.error("refresh_failed duration_ms=%d reason=%s", cost_ms, e)
        raise
    finally:
        async with refresh_state_lock:
            refresh_in_progress = False


async def _get_cached_data() -> tuple[list, list, str]:
    """读取缓存数据，返回 (trending, vibe, updated_at)"""
    trending_cache = await load_cache("trending")
    vibe_cache = await load_cache("vibe")
    trending = trending_cache["data"]
    vibe = vibe_cache["data"]
    updated_at = trending_cache["updated_at"]
    return trending, vibe, updated_at


@asynccontextmanager
async def lifespan(app: FastAPI):
    # startup
    await init_db()
    try:
        await refresh_data()
    except Exception as e:
        logger.error("首次抓取失败: %s", e)
    interval = int(os.getenv("FETCH_INTERVAL", "60"))
    scheduler.add_job(
        refresh_data,
        "interval",
        minutes=interval,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=300,
    )
    scheduler.start()
    yield
    # shutdown
    scheduler.shutdown()
    await close_db()


app = FastAPI(title="GitHub Trending Tracker", lifespan=lifespan)


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    trending, vibe, updated_at = await _get_cached_data()
    return templates.TemplateResponse("index.html", {
        "request": request,
        "trending": trending,
        "vibe": vibe,
        "updated_at": updated_at,
    })


@app.post("/refresh")
async def manual_refresh():
    try:
        await refresh_data()
        return JSONResponse(status_code=200, content={"status": "ok", "message": "刷新成功"})
    except RuntimeError as e:
        if str(e) == "refresh_in_progress":
            return JSONResponse(status_code=409, content={"status": "error", "message": "刷新进行中"})
        logger.error("手动刷新失败: %s", e)
        return JSONResponse(status_code=500, content={"status": "error", "message": str(e)})
    except Exception as e:
        logger.error("手动刷新失败: %s", e)
        return JSONResponse(status_code=500, content={"status": "error", "message": str(e)})


@app.get("/export.md", response_class=PlainTextResponse)
async def export_md():
    trending, vibe, updated_at = await _get_cached_data()
    md = generate_markdown(trending, vibe, updated_at)
    return PlainTextResponse(
        content=md,
        media_type="text/markdown",
        headers={"Content-Disposition": "attachment; filename=github-trending.md"},
    )


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8080"))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=True)
