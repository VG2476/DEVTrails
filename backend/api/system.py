"""Health, live updates and payment webhooks."""
import asyncio
import hashlib
import hmac
import json
import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import JSONResponse, StreamingResponse

import cache
import db
from api.deps import staff
from config.settings import get_settings
from queueing import jobs
from services import monitor
from utils import clock

router = APIRouter(tags=["system"])


@router.get("/alive")
async def alive():
    """This process is running. The front door uses it, so pages still open when a database is down."""
    return {"status": "ok"}


@router.get("/health")
async def health():
    mysql, redis = await asyncio.gather(monitor.mysql_up(), cache.ping())
    status = "ok" if mysql and redis else "degraded" if mysql else "down"
    return JSONResponse(dict(status=status, mysql=mysql, redis=redis), 200 if mysql else 503)


@router.get("/health/detail", dependencies=[Depends(staff)])
async def health_detail():
    return await monitor.health()


@router.get("/monitoring", dependencies=[Depends(staff)])
async def monitoring():
    """Payout speed, queues, errors, and what needs attention."""
    return await cache.cached("monitoring", 5, monitor.overview)


@router.post("/live/ticket", dependencies=[Depends(staff)])
async def live_ticket():
    """The browser can't send a login header on a live stream, so it swaps its login for a one-time ticket."""
    ticket = secrets.token_urlsafe(16)
    if not await cache.put(f"ticket:{ticket}", 1, 30):
        raise HTTPException(503, "Live updates are off; the page will refresh by itself")
    return {"ticket": ticket}


@router.get("/live")
async def live(request: Request, ticket: str = Query("", max_length=60)):
    if not ticket or not await cache.attempt(lambda r: r.getdel(f"ticket:{ticket}")):
        raise HTTPException(401, "Please log in")

    async def stream():
        yield "retry: 3000\nevent: ready\ndata: {}\n\n"
        try:
            async with cache.client().pubsub() as listener:
                await listener.subscribe("live")
                while not await request.is_disconnected():
                    message = await listener.get_message(ignore_subscribe_messages=True, timeout=10)
                    yield f"data: {message['data']}\n\n" if message else ": still here\n\n"
        except cache.DOWN:
            return  # the browser notices and falls back to refreshing every 15 seconds
    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/webhooks/payments")
async def payment_webhook(request: Request, x_razorpay_signature: str = Header(""), x_razorpay_event_id: str = Header("")):
    secret, raw = get_settings().WEBHOOK_SECRET, await request.body()
    expected = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    if not secret or not hmac.compare_digest(expected.encode(), x_razorpay_signature.encode()):
        raise HTTPException(401, "Invalid signature")
    if not x_razorpay_event_id:
        raise HTTPException(400, "Missing event id")
    body = json.loads(raw)
    entity = body.get("payload", {}).get("payout", {}).get("entity", {})
    async with db.tx() as c:
        r = await db.run(c, "INSERT IGNORE INTO processed_webhooks VALUES (:i, :n)",
                         i=x_razorpay_event_id[:100], n=clock.utcnow())
        if r.rowcount != 1:
            return {"status": "repeat"}
        # The message is only a hint to look the payment up; it never marks anything paid by itself.
        payout_id = str(entity.get("reference_id", ""))[:36]
        if await db.row(c, "SELECT id FROM payouts WHERE id = :i AND status = 'sending'", i=payout_id):
            await db.run(c, "UPDATE payouts SET next_attempt_at = NULL WHERE id = :i", i=payout_id)
            await jobs.enqueue(c, "payouts", "payouts.send", {"payout_id": payout_id}, key=f"hook:{x_razorpay_event_id[:90]}")
    return {"status": "accepted"}
