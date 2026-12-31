"""Areas we cover, and finding the nearest one to a location."""
import cache
import db
from services.fraud import distance_km

MAX_DISTANCE_KM = 8


async def everything() -> list[dict]:
    async def load():
        return await db.fetch("SELECT pincode, area, city, lat, lng FROM zones ORDER BY city, area")
    return await cache.cached("areas", 300, load)


async def nearest(lat: float, lng: float) -> dict | None:
    found = min(await everything(), key=lambda z: distance_km(lat, lng, z["lat"], z["lng"]), default=None)
    return found if found and distance_km(lat, lng, found["lat"], found["lng"]) <= MAX_DISTANCE_KM else None
