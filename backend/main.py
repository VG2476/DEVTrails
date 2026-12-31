"""The API. Background work runs in run_worker.py and run_scheduler.py."""
import asyncio
import logging
import socket
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

import cache
import db
from api import auth, chat, demo, insights, me, operations, system
from config.settings import get_settings
from ml import models
from utils import errors
from utils.heartbeat import beat_forever

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)  # its lines include full web addresses, some with keys


@asynccontextmanager
async def lifespan(_: FastAPI):
    models.status()  # load now, so the first request isn't slow
    beat = asyncio.create_task(beat_forever("api", socket.gethostname()))
    yield
    beat.cancel()
    await cache.close()
    await db.dispose()


app = FastAPI(title="GigKavach API", version="2.0", lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in get_settings().ALLOWED_ORIGINS.split(",") if o.strip()],
                   allow_methods=["GET", "POST", "PUT", "DELETE"], allow_headers=["Authorization", "Content-Type", "X-Share-Token"], expose_headers=["X-Read-Only"])
for part in (auth, insights, operations, chat, demo, me, system):
    app.include_router(part.router, prefix="/api/v1")


@app.middleware("http")
async def mark_read_only(request: Request, call_next):
    db.used_standby.set(flag := [False])
    response = await call_next(request)
    if flag[0]:
        response.headers["X-Read-Only"] = "true"
    return response


@app.exception_handler(db.DatabaseDown)
async def database_down(_: Request, __: db.DatabaseDown):
    return JSONResponse({"detail": "The main database is unavailable, so nothing can be changed right now. Please try again soon."}, 503)


@app.exception_handler(Exception)
async def unexpected(request: Request, e: Exception):
    route = request.scope.get("route")  # its pattern, so no id or phone number is kept
    await errors.note("api", f"{request.method} {route.path if route else 'unknown'}", e)
    return JSONResponse({"detail": "Something went wrong on our side."}, 500)
