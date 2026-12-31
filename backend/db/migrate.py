"""Applies db/schema/*.sql in order, once each.  Usage: python -m db.migrate"""
import asyncio
import re
from pathlib import Path

from sqlalchemy import text

import db
from config.settings import get_settings

SCHEMA = Path(__file__).parent / "schema"


def statements(sql: str) -> list[str]:
    sql = re.sub(r"^\s*--.*$", "", sql, flags=re.M)
    return [s.strip() for s in re.split(r";\s*(?:\n|$)", sql) if s.strip()]


async def run() -> list[str]:
    applied_now = []
    async with db.primary().connect() as c:
        c = await c.execution_options(isolation_level="AUTOCOMMIT")
        # Several containers may start together; only one may migrate at a time.
        if not (await c.execute(text("SELECT GET_LOCK('gk_migrate', 60)"))).scalar():
            raise RuntimeError("another migration is still running")
        try:
            await c.execute(text("CREATE TABLE IF NOT EXISTS schema_migrations ("
                                 "name VARCHAR(100) PRIMARY KEY, applied_at DATETIME DEFAULT CURRENT_TIMESTAMP)"))
            done = {r[0] for r in await c.execute(text("SELECT name FROM schema_migrations"))}
            for file in sorted(SCHEMA.glob("*.sql")):
                if file.name in done:
                    continue
                for statement in statements(file.read_text(encoding="utf-8")):
                    await c.exec_driver_sql(statement)
                await c.execute(text("INSERT INTO schema_migrations (name) VALUES (:n)"), {"n": file.name})
                applied_now.append(file.name)
        finally:
            await c.execute(text("SELECT RELEASE_LOCK('gk_migrate')"))
    return applied_now


async def recreate_test_database() -> None:
    name = get_settings().MYSQL_DATABASE
    if not name.startswith("gigkavach_test_"):
        raise RuntimeError("refusing to drop a database that isn't a test database")
    server = db.make_engine(get_settings().MYSQL_HOST, database="")
    async with server.begin() as c:
        await c.execute(text(f"DROP DATABASE IF EXISTS `{name}`"))
        await c.execute(text(f"CREATE DATABASE `{name}` CHARACTER SET utf8mb4"))
    await server.dispose()
    await run()


async def _main():
    print("Applied:", ", ".join(await run()) or "nothing new")
    await db.dispose()


if __name__ == "__main__":
    asyncio.run(_main())
