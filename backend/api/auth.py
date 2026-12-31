from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

import db
from api.deps import limit, who
from services import auth

router = APIRouter(prefix="/auth", tags=["login"])
PHONE = Field(pattern=r"^\+91\d{10}$")


class Login(BaseModel):
    email: str = Field(max_length=190)
    password: str = Field(max_length=200)


class Refresh(BaseModel):
    refresh_token: str = Field(max_length=200)


class Phone(BaseModel):
    phone: str = PHONE


class Code(BaseModel):
    phone: str = PHONE
    code: str = Field(pattern=r"^\d{6}$")


async def _or_401(work):
    try:
        return await work
    except auth.AuthError as e:
        raise HTTPException(401, str(e)) from e


@router.post("/login", dependencies=[limit("login", 10)])
async def login(body: Login):
    return await _or_401(auth.admin_login(body.email, body.password))


@router.post("/refresh", dependencies=[limit("refresh", 60)])
async def refresh(body: Refresh):
    return await _or_401(auth.refresh(body.refresh_token))


@router.post("/logout", status_code=204)
async def logout(body: Refresh):
    await auth.logout(body.refresh_token)


@router.get("/me")
async def me(user: dict = Depends(who)):
    table = "workers" if user["role"] == "worker" else "admins"
    return dict(user, name=await db.scalar(f"SELECT name FROM {table} WHERE id = :i", i=user["id"]))


@router.post("/worker/code", dependencies=[limit("code", 10)])
async def worker_code(body: Phone):
    await auth.send_code(body.phone)
    return {"detail": "If this number is registered, a code is on its way in chat."}


@router.post("/worker/login", dependencies=[limit("worker-login", 15)])
async def worker_login(body: Code):
    return await _or_401(auth.worker_login(body.phone, body.code))
