"""The chat simulator."""
import asyncio

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field

import db
from api.auth import PHONE
from api.deps import limit, network, staff
from services.chat import cards, router as chat, views
from services.payouts import mask_phone
from utils import clock

router = APIRouter(prefix="/chat", tags=["chat"], dependencies=[Depends(staff)])


async def _may_use(phone: str, user: dict) -> None:
    """Visitors may only chat as sample workers, or as a new made-up number."""
    if user["role"] == "admin":
        return
    sample = await db.scalar("SELECT is_sample FROM workers WHERE phone = :p", p=phone)
    if sample is None and not phone.startswith("+9100000"):
        raise HTTPException(403, "Use a sample number that starts with +91 00000")
    if sample is not None and not sample:
        raise HTTPException(403, "Visitors can only chat as sample workers")


@router.get("/contacts")
async def contacts(user: dict = Depends(staff)):
    rows = await db.fetch("SELECT w.phone, w.name, w.language, v.area, v.city, EXISTS (SELECT 1 FROM telegram_links t WHERE t.phone = w.phone) AS telegram, (SELECT MAX(id) FROM messages m WHERE m.phone = w.phone) AS latest FROM workers w "
                          "JOIN v_worker_summary v ON v.id = w.id WHERE w.is_sample OR :admin ORDER BY latest DESC, w.name LIMIT 40", admin=user["role"] == "admin")
    return [dict(phone=r["phone"], label=mask_phone(r["phone"]), name=r["name"], area=r["area"], city=r["city"], language=r["language"], telegram=bool(r["telegram"])) for r in rows]


@router.get("/{phone}/messages")
async def messages(phone: str, after: int = Query(0, ge=0), user: dict = Depends(staff)):
    await _may_use(phone, user)
    rows = await db.fetch("SELECT * FROM (SELECT * FROM messages WHERE phone = :p AND id > :a "
                          "ORDER BY id DESC LIMIT 100) m ORDER BY id", p=phone, a=after)
    offline = await db.scalar("SELECT is_offline FROM simulator_phones WHERE phone = :p", p=phone)
    shown = ("id", "direction", "channel", "kind", "body", "status", "error")
    return dict(offline=bool(offline), messages=[dict({k: r[k] for k in shown}, buttons=db.loads(r["buttons"]) or [], created_at=clock.iso(r["created_at"]),
                                                      view=await _view(r)) for r in rows])


async def _view(r: dict) -> dict | None:
    """The same design Telegram shows. Text messages and what the worker typed stay plain."""
    if r["direction"] == "in" or r["channel"] == "sms" or r["data"] is None:
        return None
    return views.as_json(await views.build(r))


@router.get("/{phone}/cards/{message_id}")
async def card(phone: str, message_id: int, user: dict = Depends(staff)):
    await _may_use(phone, user)
    m = await db.one("SELECT * FROM messages WHERE id = :i AND phone = :p", i=message_id, p=phone)
    v = m and m["data"] is not None and await views.build(m)
    if not v or not v.card:
        raise HTTPException(404, "This message has no card")
    image = await asyncio.to_thread(cards.draw, v.card[0], db.loads(m["data"]).get("language", "en"), v.card[1])
    return Response(image, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=60"})


class Inbound(BaseModel):
    phone: str = PHONE
    text: str = Field(min_length=1, max_length=500)
    key: str | None = Field(None, max_length=60)
    same_device: bool = False  # show what happens when one phone signs up many people


@router.post("/inbound", status_code=202, dependencies=[limit("chat", 120)])
async def inbound(body: Inbound, request: Request, user: dict = Depends(staff)):
    await _may_use(body.phone, user)
    # The simulator plays many phones from one browser, so the many-sign-ups check only counts them when asked to.
    await chat.receive(body.phone, body.text, channel="simulator", network=network(request) if body.same_device else None,
                       message_key=body.key and f"in:{body.phone}:{body.key}")
    return {"status": "received"}


class Offline(BaseModel):
    offline: bool


@router.put("/{phone}/offline")
async def set_offline(phone: str, body: Offline, user: dict = Depends(staff)):
    await _may_use(phone, user)
    await db.write("INSERT INTO simulator_phones VALUES (:p, :o) ON DUPLICATE KEY UPDATE is_offline = :o", p=phone, o=body.offline)
    return {"offline": body.offline}
