"""Username sign-in: lets people type a short username (e.g. "Linko") instead of their email.

The username is turned into the email on the server and the password is checked by Supabase
Auth — the email is never shown to the visitor, and a wrong username gives exactly the same
answer as a wrong password, so nobody can discover which usernames exist.
"""
import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..config import get_settings

router = APIRouter(prefix="/api/public", tags=["login"])

WRONG = "Wrong username or password."


class UsernameLogin(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=200)


def _client() -> httpx.Client:
    return httpx.Client(timeout=15)


@router.post("/login")
def username_login(body: UsernameLogin):
    s = get_settings()
    if not (s.supabase_url and s.supabase_anon_key):
        raise HTTPException(503, "Username sign-in is not configured.")
    email = s.username_map.get(body.username.strip().lower())
    if not email:
        raise HTTPException(401, WRONG)
    with _client() as c:
        r = c.post(f"{s.supabase_url.rstrip('/')}/auth/v1/token", params={"grant_type": "password"},
                   headers={"apikey": s.supabase_anon_key}, json={"email": email, "password": body.password})
    if r.status_code != 200:
        raise HTTPException(401, WRONG)
    d = r.json()
    return {"access_token": d["access_token"], "refresh_token": d["refresh_token"]}
