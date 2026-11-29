import time

import jwt
import pytest
from alembic import command
from alembic.config import Config

from app.config import Settings
from app.models import AppUser

SECRET = "test-secret-at-least-32-characters-long!!"


def token(sub, secret=SECRET, exp_in=3600):
    return jwt.encode({"sub": sub, "aud": "authenticated", "exp": int(time.time()) + exp_in}, secret, algorithm="HS256")


@pytest.fixture
def supabase_mode(settings, monkeypatch, db):
    monkeypatch.setattr(settings, "auth_mode", "supabase")
    monkeypatch.setattr(settings, "supabase_jwt_secret", SECRET)
    for uid, role in [("u-viewer", "viewer"), ("u-research", "researcher"), ("u-admin", "super_admin")]:
        db.add(AppUser(id=uid, email=f"{uid}@example.com", role=role))
    db.commit()


def auth(sub):
    return {"Authorization": f"Bearer {token(sub)}"}


def test_tokens_required(client, supabase_mode):
    assert client.get("/api/creators").status_code == 401
    assert client.get("/api/creators", headers={"Authorization": "Bearer junk"}).status_code == 401
    bad = {"Authorization": f"Bearer {token('u-viewer', secret='wrong-secret-also-32-characters-long!')}"}
    assert client.get("/api/creators", headers=bad).status_code == 401
    expired = {"Authorization": f"Bearer {token('u-viewer', exp_in=-10)}"}
    assert client.get("/api/creators", headers=expired).status_code == 401
    assert client.get("/api/creators", headers=auth("stranger")).status_code == 403  # no platform access


def test_role_permissions(client, supabase_mode):
    body = {"name": "Role Test", "social_accounts": []}
    assert client.get("/api/creators", headers=auth("u-viewer")).status_code == 200
    assert client.post("/api/creators", json=body, headers=auth("u-viewer")).status_code == 403
    assert client.post("/api/creators", json=body, headers=auth("u-research")).status_code == 201
    assert client.delete("/api/creators/2", headers=auth("u-research")).status_code == 403
    assert client.put("/api/settings/tiers", json=[], headers=auth("u-research")).status_code == 403
    assert client.delete("/api/creators/2", headers=auth("u-admin")).status_code == 204
    assert client.get("/api/me", headers=auth("u-admin")).json()["role"] == "super_admin"


def test_unsafe_production_config_refused():
    with pytest.raises(RuntimeError):
        Settings(environment="production", auth_mode="dev", database_url="postgresql://x").validate_for_startup()
    with pytest.raises(RuntimeError):
        Settings(environment="production", auth_mode="supabase", supabase_jwt_secret="s",
                 database_url="sqlite:///x.db").validate_for_startup()
    with pytest.raises(RuntimeError):
        Settings(auth_mode="supabase", supabase_jwt_secret="").validate_for_startup()
    Settings(environment="production", auth_mode="supabase", supabase_jwt_secret="s",
             database_url="postgresql://x").validate_for_startup()  # ok


def test_security_headers(client):
    r = client.get("/health")
    assert r.headers["X-Content-Type-Options"] == "nosniff" and r.headers["X-Frame-Options"] == "DENY"


def test_providers_listed_and_disabled_until_approved(client):
    providers = {p["name"]: p for p in client.get("/api/providers").json()}
    assert set(providers) == {"mock", "youtube", "meta_instagram", "tiktok", "modash", "hypeauditor", "phyllo"}
    assert providers["mock"]["enabled"] is True
    for name in ("modash", "hypeauditor", "phyllo", "meta_instagram", "youtube", "tiktok"):
        assert providers[name]["enabled"] is False
        assert client.get(f"/api/providers/{name}/search").status_code == 409
    # No capability is invented: Modash's checklist is fully unverified.
    assert all(v["status"] == "unverified" for v in providers["modash"]["evaluation"].values())


def test_mock_provider_search_and_import(client):
    items = client.get("/api/providers/mock/search", params={"platform": "instagram"}).json()["items"]
    assert {i["username"] for i in items} == {"mock_isan_streetfood", "mock_phuket_divelog"}
    r = client.post("/api/providers/mock/import", params={"platform": "instagram", "username": "mock_isan_streetfood"})
    assert r.status_code == 201
    c = client.get(f"/api/creators/{r.json()['creator_id']}").json()
    assert c["data_label"] == "mock" and c["province"] == "Khon Kaen" and c["region"] == "Northeastern"
    assert c["tier"] == "nano" and c["social_accounts"][0]["provider_source"] == "mock"
    again = client.post("/api/providers/mock/import", params={"platform": "instagram",
                                                             "username": "mock_isan_streetfood"})
    assert again.status_code == 409


def test_migrations_run_up_and_down(tmp_path, monkeypatch, settings):
    monkeypatch.setattr(settings, "database_url", f"sqlite:///{tmp_path}/mig.db")
    cfg = Config("alembic.ini")
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
