"""A worker's own pages, by login or private link."""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

import db
from api.deps import limit, network, own_page
from services import areas, records
from services.chat import commands
from utils import clock

router = APIRouter(prefix="/me", tags=["worker"])


@router.get("/profile")
async def profile(worker_id: str = Depends(own_page("profile"))):
    return await records.profile(worker_id)


@router.get("/status")
async def status(worker_id: str = Depends(own_page("status", "start"))):
    return await records.status(worker_id)


@router.get("/history")
async def history(worker_id: str = Depends(own_page("history"))):
    return await records.history(worker_id)


@router.get("/messages")
async def inbox(worker_id: str = Depends(own_page("profile"))):
    rows = await db.fetch("SELECT body, kind, created_at FROM messages WHERE worker_id = :w AND direction = 'out' AND channel <> 'sms' AND kind <> 'login_code' "
                          "ORDER BY id DESC LIMIT 30", w=worker_id)
    return [dict(r, created_at=clock.iso(r["created_at"])) for r in rows]


class Location(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    mocked: bool = False
    device: str | None = Field(None, min_length=16, max_length=64)  # a random number the browser keeps, to notice many accounts on one phone


@router.post("/location", status_code=201, dependencies=[limit("location", 60)])
async def location(body: Location, request: Request, worker_id: str = Depends(own_page("start"))):
    area = await areas.nearest(body.lat, body.lng)
    await db.write("INSERT INTO telemetry_pings (worker_id, lat, lng, pincode, network, is_mocked, created_at) VALUES (:w, :a, :b, :p, :net, :m, :n)",
                   w=worker_id, a=body.lat, b=body.lng, p=area and area["pincode"], net=network(request), m=body.mocked, n=clock.utcnow())
    if body.device:
        await db.write("UPDATE workers SET device_id = :d WHERE id = :w AND NOT device_id <=> :d", d=body.device, w=worker_id)
    return dict(area=area and area["area"], pincode=area and area["pincode"])


@router.post("/start")
async def start(worker_id: str = Depends(own_page("start"))):
    await commands.begin_work(worker_id)
    return {"working": True}


@router.post("/stop")
async def stop(worker_id: str = Depends(own_page("start"))):
    if not await commands.end_work(worker_id):
        raise HTTPException(409, "You haven't started a shift")
    return {"working": False}
