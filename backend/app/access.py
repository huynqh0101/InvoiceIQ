"""Local sandbox identities. Store only digests of opaque session tokens."""

import hashlib
import os
import secrets
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, SecretStr

from app.db import connect

router = APIRouter(prefix="/api")
Token = Annotated[HTTPAuthorizationCredentials, Depends(HTTPBearer())]


def digest(token: str):
    return hashlib.sha256(token.encode()).hexdigest()


class Login(BaseModel):
    username: Literal["accountant", "reviewer"]
    password: SecretStr


@router.post("/login")
def login(body: Login):
    name = body.username
    password = os.getenv("IQ_" + name.upper() + "_PASSWORD", "demo-" + name)
    if not password or not secrets.compare_digest(
        password.encode(), body.password.get_secret_value().encode()
    ):
        raise HTTPException(401, "Sai tài khoản hoặc mật khẩu")
    token = secrets.token_urlsafe(32)
    with connect() as db:
        db.execute("DELETE FROM sessions WHERE expires_at <= now()")
        db.execute(
            "INSERT INTO sessions VALUES (%s,%s,now()+interval '8 hours')",
            (digest(token), name),
        )
    return {"token": token, "role": name, "username": name}


def user(auth: Token):
    with connect() as db:
        row = db.execute(
            "SELECT actor FROM sessions WHERE digest=%s AND expires_at>now()",
            (digest(auth.credentials),),
        ).fetchone()
    if not row:
        raise HTTPException(401, "Phiên đăng nhập đã hết hạn")
    return row["actor"]


Actor = Annotated[str, Depends(user)]


@router.post("/logout")
def logout(auth: Token):
    with connect() as db:
        db.execute("DELETE FROM sessions WHERE digest=%s", (digest(auth.credentials),))
    return {"ok": True}
