"""Tests run against a real MySQL and a real Redis. Each parallel runner gets its own copy."""
import os

RUNNER = os.environ.get("PYTEST_XDIST_WORKER", "gw0")
os.environ.update(
    APP_ENV="test",
    APP_SECRET="test-secret-test-secret-test-secret-00",
    WEBHOOK_SECRET="test-webhook-secret",
    MYSQL_DATABASE=f"gigkavach_test_{RUNNER}",
    REDIS_DB=str(int(RUNNER[2:]) + 1),
    LIVE_SIGNALS="false",
    CHAT_CHANNEL="simulator",
    TELEGRAM_BOT_TOKEN="0:test",  # never the real one
    PUBLIC_WEB_URL="http://localhost:8080",
    ADMIN_PASSWORD="admin-pass-123",
    DEMO_PASSWORD="demo-pass-123",
)

import pytest
from sqlalchemy import text

import cache
import db
from db import migrate
from utils import clock

KEEP = {"schema_migrations", "plans"}


@pytest.fixture(scope="session", autouse=True)
async def database():
    await migrate.recreate_test_database()
    yield
    await db.dispose()


@pytest.fixture(autouse=True)
async def clean(database):
    async with db.tx() as c:
        tables = [r[0] for r in await c.execute(text(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = DATABASE() AND table_type = 'BASE TABLE' AND table_rows IS NOT NULL"))]
        await c.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
        for t in tables:
            if t not in KEEP:
                await c.execute(text(f"DELETE FROM `{t}`"))
        await c.execute(text("SET FOREIGN_KEY_CHECKS = 1"))
    await cache.client().flushdb()
    cache.reset_breaker()
    yield
    clock.set_fixed(None)
