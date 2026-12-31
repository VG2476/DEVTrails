"""Values admins can change on the Settings page. Defaults live here."""
import cache
import db
from config.cities import CITY_BASELINE
from utils import clock

DEFAULTS = {"trigger_score": 65, "loss_ratio_alert": 80, "city_baseline": CITY_BASELINE}


async def all_values() -> dict:
    async def load():
        saved = {r["name"]: db.loads(r["value"]) for r in await db.fetch("SELECT name, value FROM app_settings")}
        values = {**DEFAULTS, **saved}
        # MySQL sorts the names inside JSON its own way; the page must always list the cities in the same order.
        values["city_baseline"] = {city: values["city_baseline"].get(city, usual) for city, usual in CITY_BASELINE.items()}
        return values
    return await cache.cached("settings", 60, load)


async def get(name: str):
    return (await all_values())[name]


async def save(c, values: dict) -> None:
    for name, value in values.items():
        if name not in DEFAULTS:
            raise KeyError(name)
        await db.run(c, "INSERT INTO app_settings VALUES (:n, CAST(:v AS JSON), :t) "
                        "ON DUPLICATE KEY UPDATE value = CAST(:v AS JSON), updated_at = :t",
                     n=name, v=value if isinstance(value, dict) else str(value), t=clock.utcnow())
