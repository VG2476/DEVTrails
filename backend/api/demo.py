from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

import cache
from api.auth import PHONE
from api.deps import admin, limit, staff
from db import seed
from services import demo

router = APIRouter(prefix="/demo", tags=["demo"], dependencies=[Depends(staff)])


class Storm(BaseModel):
    pincode: str = Field(pattern=r"^\d{6}$")
    kind: Literal["storm", "heatwave", "smog", "curfew"] = "storm"
    hours: int = Field(2, ge=1, le=6)


@router.post("/storm", status_code=202, dependencies=[limit("storm", 10)])
async def start_storm(body: Storm):
    try:
        return {"id": await demo.start(body.pincode, body.kind, body.hours)}
    except demo.DemoError as e:
        raise HTTPException(409, str(e)) from e


@router.get("/storm/{run_id}")
async def storm_progress(run_id: str):
    found = await demo.progress(run_id)
    if not found:
        raise HTTPException(404, "Demo run not found")
    return found


class Phone(BaseModel):
    phone: str = PHONE


@router.post("/skip-wait")
async def skip_wait(body: Phone, user: dict = Depends(staff)):
    if not await demo.skip_wait(body.phone, admin=user["role"] == "admin"):
        raise HTTPException(409, "This worker isn't waiting for cover to start")
    return {"status": "covered"}


@router.post("/reset")
async def reset(_: dict = Depends(admin)):
    """Replace everything with fresh demo data."""
    await seed.run(reset=True)
    await cache.drop("dashboard", "zones", "settings")
    await cache.publish("reset")
    return {"status": "reset"}
