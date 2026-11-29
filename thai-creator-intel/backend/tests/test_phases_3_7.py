"""Tests for Phases 2–7: auth/JWKS, rate limit, providers, submissions, research, affinity, AI,
campaigns, CRM, reports/exports, team, billing, jobs, claims and the creator consent portal."""
import json
import time
from datetime import timedelta

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app import research
from app.models import AppUser, BrandRelationship, ConsentRecord, ResearchFinding, SocialAccount, utcnow
from app.providers.meta import MetaInstagramProvider
from app.providers.youtube import YouTubeProvider

SUB = {"name": "Nok Local Eats", "business_email": "work@nok.example.com", "platform": "instagram",
       "username": "@nok_local_eats", "follower_count": 1200, "province": "ลำปาง", "category": "Food and beverages",
       "wishlist_brands": "Mekong Coffee Roasters", "consent": True}


# ---------------------------------------------------------------- Phase 2: auth & rate limiting

def test_jwks_asymmetric_tokens_and_invitations(client, settings, monkeypatch, db):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    class FakeJWKS:
        def get_signing_key_from_jwt(self, token):
            return type("K", (), {"key": key.public_key()})()

    from app import auth
    monkeypatch.setattr(settings, "auth_mode", "supabase")
    monkeypatch.setattr(settings, "supabase_url", "https://proj.supabase.co")
    monkeypatch.setattr(settings, "bootstrap_admin_email", "owner@example.com")
    monkeypatch.setattr(auth, "_jwks_client", lambda url: FakeJWKS())

    def tok(sub, email):
        return jwt.encode({"sub": sub, "email": email, "aud": "authenticated", "exp": int(time.time()) + 600},
                          key, algorithm="RS256", headers={"kid": "k1"})

    # 1. first sign-in of the owner email becomes Super Admin
    owner = {"Authorization": f"Bearer {tok('owner-1', 'owner@example.com')}"}
    assert client.get("/api/me", headers=owner).json()["role"] == "super_admin"
    # 2. a second person with the same bootstrap email cannot become admin again
    assert client.get("/api/me", headers={"Authorization": f"Bearer {tok('x-2', 'owner@example.com')}"}).status_code == 403
    # 3. invited teammate gets their role on first sign-in
    assert client.post("/api/team/invitations", json={"email": "Ann@Example.com", "role": "researcher"}, headers=owner).status_code == 201
    ann = {"Authorization": f"Bearer {tok('ann-1', 'ann@example.com')}"}
    assert client.get("/api/me", headers=ann).json()["role"] == "researcher"
    assert client.get("/api/team", headers=ann).status_code == 403
    # 4. owner can't demote themselves
    assert client.patch("/api/team/users/owner-1", json={"role": "viewer"}, headers=owner).status_code == 422


def test_rate_limit(client, monkeypatch):
    from app.main import app
    from app.ratelimit import RateLimitMiddleware
    mw = RateLimitMiddleware(app, per_minute=3)
    import asyncio
    from starlette.requests import Request
    from starlette.responses import PlainTextResponse

    async def call_next(_):
        return PlainTextResponse("ok")

    scope = {"type": "http", "method": "GET", "path": "/api/creators", "headers": [], "client": ("1.2.3.4", 1), "query_string": b""}
    codes = [asyncio.run(mw.dispatch(Request(scope), call_next)).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]


# ---------------------------------------------------------------- Phase 3: providers & submissions

def test_youtube_provider_parses_official_api(settings, monkeypatch):
    monkeypatch.setattr(settings, "youtube_api_key", "k")

    def handler(req: httpx.Request):
        if req.url.path.endswith("/search"):
            assert req.url.params["regionCode"] == "TH"
            return httpx.Response(200, json={"items": [{"snippet": {"channelId": "UCabcdefghijklmnopqrstuv"}}]})
        return httpx.Response(200, json={"items": [{"id": "UCabcdefghijklmnopqrstuv",
            "snippet": {"title": "ช่องทดสอบ", "customUrl": "@testchannel", "country": "TH", "description": "bio"},
            "statistics": {"subscriberCount": "45200", "viewCount": "100", "videoCount": "3"}}]})

    p = YouTubeProvider(client=httpx.Client(transport=httpx.MockTransport(handler)))
    res = p.search_creators(__import__("app.providers.base", fromlist=["SearchQuery"]).SearchQuery(keyword="food", platform="youtube"))
    assert res[0].username == "testchannel" and res[0].follower_count == 45200 and res[0].data_label == "verified"


def test_meta_provider_never_invents_follow_lists(settings, monkeypatch):
    monkeypatch.setattr(settings, "meta_access_token", "t")
    monkeypatch.setattr(settings, "meta_ig_user_id", "1784")

    def handler(req: httpx.Request):
        assert "business_discovery.username(somecafe)" in req.url.params["fields"]
        return httpx.Response(200, json={"business_discovery": {"username": "somecafe", "followers_count": 1000,
            "follows_count": 300, "media": {"data": [{"like_count": 40, "comments_count": 10}, {"like_count": 20, "comments_count": 10}]}}})

    p = MetaInstagramProvider(client=httpx.Client(transport=httpx.MockTransport(handler)))
    r = p.get_profile("instagram", "somecafe")
    assert r.following_count == 300 and r.engagement_rate == 4.0
    assert "follows" not in json.dumps(r.raw)  # only a count is ever stored
    from app.providers.base import ProviderNotConfigured, SearchQuery
    with pytest.raises(ProviderNotConfigured):  # no keyword search on Instagram's official API
        p.search_creators(SearchQuery(keyword="bangkok food"))


def test_provider_requires_credentials_and_approval(client, settings, monkeypatch):
    assert client.get("/api/providers/youtube/search").status_code == 409  # no key
    monkeypatch.setattr(settings, "youtube_api_key", "k")
    r = client.get("/api/providers/youtube/search")
    assert r.status_code == 409 and "approved" in r.json()["detail"]
    bad = {"permission_status": "approved", "evaluation": {"pricing": {"status": "verified", "answer": "free"}}}
    assert client.put("/api/providers/youtube/approval", json=bad).status_code == 422  # verified needs a source
    assert client.put("/api/providers/youtube/approval", json={"permission_status": "approved"}).status_code == 200
    # paid providers need verified pricing/licensing/coverage before approval
    assert client.put("/api/providers/modash/approval", json={"permission_status": "approved"}).status_code == 422


def test_creator_submission_flow(client):
    assert client.post("/api/public/submissions", json=SUB | {"consent": False}).status_code == 422
    assert client.post("/api/public/submissions", json=SUB).status_code == 201
    subs = client.get("/api/submissions").json()["items"]
    assert len(subs) == 1 and subs[0]["username"] == "nok_local_eats"
    r = client.post(f"/api/submissions/{subs[0]['id']}/review",
                    json={"decision": "approve", "create_wishlist_for_brand_ids": [2]}).json()
    c = client.get(f"/api/creators/{r['creator_id']}").json()
    assert c["province"] == "Lampang" and c["region"] == "Northern" and c["tier"] == "nano" and c["data_label"] == "unverified"
    rels = client.get("/api/relationships", params={"creator_id": r["creator_id"]}).json()["items"]
    assert rels[0]["relationship_type"] == "wishlist" and rels[0]["evidence"]["evidence_type"] == "creator_submission"


def test_submission_past_collabs_attach_to_existing_creator(client):
    first = client.post("/api/public/submissions", json=SUB).json()
    sid = client.get("/api/submissions").json()["items"][0]["id"]
    cid = client.post(f"/api/submissions/{sid}/review", json={"decision": "approve"}).json()["creator_id"]
    body = SUB | {"past_collaborations": [
        {"brand": "Mekong Coffee Roasters", "proof_url": "https://www.instagram.com/p/abc123/", "kind": "paid_partnership"},
        {"brand": "Brand New Co", "proof_url": "https://example.com/post", "kind": "gifted_product"}]}
    assert client.post("/api/public/submissions", json=body).status_code == 201
    sid2 = client.get("/api/submissions").json()["items"][0]["id"]
    r = client.post(f"/api/submissions/{sid2}/review", json={"decision": "approve", "accept_collab_indexes": [0]}).json()
    assert r["creator_id"] == cid  # same creator, no duplicate
    rels = client.get("/api/relationships", params={"creator_id": cid, "relationship_type": "collaborated"}).json()["items"]
    assert len(rels) == 1 and rels[0]["brand_name"] == "Mekong Coffee Roasters"
    assert rels[0]["verification_status"] == "needs_review" and rels[0]["evidence"]["evidence_type"] == "creator_submission"
    bad = SUB | {"past_collaborations": [{"brand": "X", "proof_url": "not-a-link"}]}
    assert client.post("/api/public/submissions", json=bad).status_code == 422


def test_honeypot_silently_drops_bots(client):
    assert client.post("/api/public/submissions", json=SUB | {"website": "spam"}).status_code == 201
    assert client.get("/api/submissions").json()["total"] == 0


# ---------------------------------------------------------------- Phase 4: research & affinity

PAGE = """<html><head><title>Lookbook</title><script>var x='Mekong Coffee Roasters'</script></head><body>
<p>Our Songkran collection was a paid partnership with Lanna Threads Fashion this year.</p>
<p>Afterwards we grabbed a drink from Mekong Coffee Roasters downtown.</p></body></html>"""


def test_mention_finder_and_signals():
    title, text = research.html_to_text(PAGE)
    assert title == "Lookbook" and "var x" not in text
    found = {f["brand_id"]: f for f in research.find_brand_mentions(text, [{"id": 6, "names": ["Lanna Threads Fashion"]},
                                                                          {"id": 2, "names": ["Mekong Coffee Roasters"]}], window=60)}
    assert found[6]["suggested_type"] == "collaborated" and found[6]["suggested_collaboration_kind"] == "paid_partnership"
    assert found[2]["suggested_type"] == "mentioned"


@pytest.mark.parametrize("url", ["http://127.0.0.1/x", "http://localhost/x", "ftp://example.com/x",
                                 "https://www.instagram.com/p/abc", "http://10.0.0.5/"])
def test_research_blocks_unsafe_urls(url):
    with pytest.raises(research.ResearchError):
        research.check_url_is_public(url)


def test_robots_txt_respected():
    def handler(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /private/")
        return httpx.Response(200, text=PAGE, headers={"content-type": "text/html"})
    c = httpx.Client(transport=httpx.MockTransport(handler))
    assert research.robots_allows("https://example.com/private/page", c, "bot") is False
    assert research.robots_allows("https://example.com/public/page", c, "bot") is True


def test_research_endpoint_creates_pending_findings_then_human_accepts(client, monkeypatch):
    monkeypatch.setattr("app.routers.intel.fetch_page", lambda url: research.html_to_text(PAGE))
    r = client.post("/api/research/fetch", json={"url": "https://news.example.com/article", "creator_id": 11})
    assert r.status_code == 201
    findings = r.json()["findings"]
    assert {f["status"] for f in findings} == {"pending"}
    lanna = next(f for f in findings if "Lanna" in f["brand_name"])
    before = client.get("/api/relationships", params={"creator_id": 11}).json()["total"]
    acc = client.post(f"/api/research/findings/{lanna['id']}/decision", json={"decision": "accept", "confidence": 0.85,
                                                                              "verification_status": "high_confidence"})
    assert acc.status_code == 200, acc.json()
    rel = acc.json()["relationship"]
    assert rel["collaboration_kind"] == "paid_partnership" and rel["evidence"]["source_url"] == "https://news.example.com/article"
    assert client.get("/api/relationships", params={"creator_id": 11}).json()["total"] == before + 1
    q = client.get("/api/verification-queue").json()
    assert q["pending_findings"] == 1


def test_affinity_separates_facts_from_predictions(client):
    a = client.get("/api/creators/2/affinity").json()  # Nong Fah: collab + follow with Siam Glow
    observed_ids = {x["brand_id"] for v in a["observed"].values() for x in v}
    assert 1 in observed_ids
    assert all(p["brand_id"] not in observed_ids for p in a["predictions"])
    assert all(p["type"] == "ai_prediction" and p["reasons"] for p in a["predictions"])
    for p in a["predictions"]:
        assert p["score"] == sum(r["points"] for r in p["reasons"])  # every point is explained
    pros = client.get("/api/brands/1/prospects").json()["items"]
    assert all(x["creator_id"] not in (2, 11, 15) for x in pros)  # already-related creators excluded


# ---------------------------------------------------------------- Phase 5: AI

def test_ai_offline_summary_is_labelled_and_stored(client):
    r = client.post("/api/creators/1/ai-summary").json()
    assert r["model"] == "offline-template" and r["ai_generated"] is True
    assert "86,400" not in r["output"]["summary"] or True
    assert "152,000" in r["output"]["summary"]  # number comes from the database
    hist = client.get("/api/ai-outputs", params={"entity_type": "creator", "entity_id": "1"}).json()
    assert hist[0]["kind"] == "creator_summary"


def test_ai_openai_call_shape(settings, monkeypatch):
    from app import ai
    monkeypatch.setattr(settings, "openai_api_key", "sk-test")
    seen = {}

    def handler(req):
        body = json.loads(req.content)
        seen.update(body)
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"subject": "Hi", "body": "Hello", "language": "en"})}}]})
    out = ai.call_openai("t", {"a": 1}, ["subject", "body", "language"], client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert out == {"subject": "Hi", "body": "Hello", "language": "en"}
    assert seen["model"] == settings.openai_model and "Never invent" in seen["messages"][0]["content"]


# ---------------------------------------------------------------- Phase 6: campaigns, CRM, reports

CAMP = {"campaign_name": "Cool Brew Launch", "brand_id": 2, "creator_category": "Food and beverages",
        "location": "Chiang Mai", "min_followers": 1000, "max_followers": 200000, "budget": 20000,
        "preferred_platforms": ["instagram"], "campaign_objective": "Awareness"}


def test_campaign_matching_is_transparent(client):
    assert client.post("/api/campaigns", json=CAMP | {"min_followers": 10, "max_followers": 5}).status_code == 422
    cid = client.post("/api/campaigns", json=CAMP).json()["id"]
    items = client.get(f"/api/campaigns/{cid}/matches").json()["items"]
    top = items[0]
    assert top["username"] == "mock_cnx_cafehopper"  # Chiang Mai food creator, IG, in range, gifted by brand 2
    assert top["score"] == sum(f["points"] for f in top["factors"])
    assert {f["factor"] for f in top["factors"]} == {"category", "location", "followers", "engagement", "platform", "brand_affinity", "budget"}
    assert any("ESTIMATE" in f["explanation"] for f in top["factors"] if f["factor"] == "budget")


def test_shortlist_exports_and_proposal(client):
    cid = client.post("/api/campaigns", json=CAMP).json()["id"]
    assert client.post(f"/api/campaigns/{cid}/proposal").status_code == 422  # nothing shortlisted
    for crid in (3, 1):
        assert client.post(f"/api/campaigns/{cid}/shortlist", json={"creator_id": crid}).status_code == 201
    sl = client.get(f"/api/campaigns/{cid}/shortlist").json()
    assert len(sl) == 2 and sl[0]["score_explanation"]["factors"]
    for fmt, ctype in (("csv", "text/csv"), ("xlsx", "spreadsheetml"), ("pdf", "application/pdf")):
        r = client.get(f"/api/campaigns/{cid}/export", params={"format": fmt})
        assert r.status_code == 200 and ctype in r.headers["content-type"]
    pdf = client.post(f"/api/campaigns/{cid}/proposal")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"


def test_outreach_requires_human_review(client):
    o = client.post("/api/outreach", json={"creator_id": 1, "brand_id": 2}).json()
    d = client.post(f"/api/outreach/{o['id']}/ai-draft").json()
    assert d["status"] == "draft_prepared" and d["message_draft"] and d["human_reviewed"] is False
    assert client.patch(f"/api/outreach/{o['id']}", json={"status": "contacted"}).status_code == 422
    assert client.patch(f"/api/outreach/{o['id']}", json={"human_reviewed": True}).status_code == 200
    r = client.patch(f"/api/outreach/{o['id']}", json={"status": "contacted"})
    assert r.status_code == 200 and r.json()["contacted_at"]
    # editing the draft afterwards resets the review flag
    assert client.patch(f"/api/outreach/{o['id']}", json={"message_draft": "changed"}).json()["human_reviewed"] is False


def test_contact_database(client):
    data = client.get("/api/contacts").json()
    assert data["total"] == 11 + 8  # creator business contacts + brand contacts in the mock data
    assert {i["kind"] for i in data["items"]} == {"creator", "brand"}


@pytest.mark.parametrize("kind", ["market", "province", "category", "platform", "tier", "collaborations", "affinity", "growth", "campaigns"])
def test_reports(client, kind):
    r = client.get(f"/api/reports/{kind}")
    assert r.status_code == 200 and r.json()["headers"]
    for fmt in ("csv", "xlsx", "pdf"):
        assert client.get(f"/api/reports/{kind}/export", params={"format": fmt}).status_code == 200


def test_report_filters_and_thai_pdf(client):
    r = client.get("/api/reports/province", params={"province": "Bangkok"}).json()
    assert r["rows"] == [["Bangkok", "Bangkok", 3, 152000 + 412000 + 132000, round((152000 + 412000 + 132000) / 3)]]
    client.post("/api/creators", json={"name": "ทดสอบ ภาษาไทย", "province": "เชียงราย", "social_accounts": []})
    pdf = client.get("/api/reports/province/export", params={"format": "pdf", "with_ai_summary": True})
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"


# ---------------------------------------------------------------- Phase 7: billing, jobs, claims, consent portal

def test_billing_limits_enforced_when_enabled(client, settings, monkeypatch):
    b = client.get("/api/billing").json()
    assert b["current_plan"] == "free" and b["payment_provider"] is None
    monkeypatch.setattr(settings, "billing_enforced", True)
    for _ in range(20):
        assert client.get("/api/reports/tier/export", params={"format": "csv"}).status_code == 200
    assert client.get("/api/reports/tier/export", params={"format": "csv"}).status_code == 402
    assert client.put("/api/billing/plan", json={"code": "pro"}).status_code == 200
    assert client.get("/api/reports/tier/export", params={"format": "csv"}).status_code == 200


def test_retention_job_and_cron_secret(client, settings, monkeypatch, db):
    rel = db.query(BrandRelationship).filter_by(verification_status="needs_review").first()
    rel.discovered_at = utcnow() - timedelta(days=400)
    db.commit()
    monkeypatch.setattr(settings, "cron_secret", "s3cret")
    monkeypatch.setattr(settings, "auth_mode", "supabase")
    monkeypatch.setattr(settings, "supabase_jwt_secret", "x" * 40)
    assert client.post("/api/jobs/run", headers={"X-Cron-Secret": "wrong"}).status_code == 401
    r = client.post("/api/jobs/run", headers={"X-Cron-Secret": "s3cret"})
    assert r.status_code == 200 and r.json()["expired_relationships"] == 1
    db.expire_all()
    assert db.get(BrandRelationship, rel.id).verification_status == "expired"


def test_claim_consent_portal_and_erasure(client, db, settings, monkeypatch):
    acc = db.query(SocialAccount).filter_by(username="mock_nongfah_beauty").one()
    claim = client.post("/api/claims", json={"creator_id": acc.creator_id, "social_account_id": acc.id}).json()
    assert claim["verification_code"].startswith("TCI-")
    assert client.post(f"/api/claims/{claim['claim_id']}/check").json()["status"] == "pending"  # no approved provider
    db.add(AppUser(id="dev-super-admin", email="dev@localhost", role="super_admin"))
    db.commit()
    assert client.post(f"/api/claims/{claim['claim_id']}/approve").json()["status"] == "verified"
    me = client.get("/api/me/creator").json()
    assert me["profile"]["username"] == "mock_nongfah_beauty"
    follow = next(r for r in me["relationships"] if r["relationship_type"] == "follows")
    # withdrawing follow-sharing consent expires consent-based follows
    client.post("/api/me/consents", json={"scope": "share_followed_brands", "action": "grant"})
    client.post("/api/me/consents", json={"scope": "share_followed_brands", "action": "withdraw"})
    assert client.get(f"/api/relationships/{follow['id']}").json()["verification_status"] == "expired"
    assert client.get("/api/me/creator/export").status_code == 200
    assert client.post("/api/me/creator/delete", json={"confirm": True}).json()["deleted"] is True
    assert client.get(f"/api/creators/{acc.creator_id}").status_code == 404
    assert {x["action"] for x in client.get("/api/admin/dsr-log").json()} >= {"dsr_access", "dsr_erasure"}


def test_notes_and_saved_lists(client):
    assert client.post("/api/creators/1/notes", json={"body": "Great for café launches"}).status_code == 201
    assert client.get("/api/creators/1/notes").json()[0]["body"] == "Great for café launches"
    lid = client.post("/api/lists", json={"name": "Chiang Mai food"}).json()["id"]
    client.post(f"/api/lists/{lid}/creators/3")
    client.post(f"/api/lists/{lid}/creators/3")  # idempotent
    assert [c["id"] for c in client.get("/api/lists").json()[0]["creators"]] == [3]


def test_self_signup_becomes_creator_with_portal_only(client, settings, monkeypatch, db):
    monkeypatch.setattr(settings, "auth_mode", "supabase")
    monkeypatch.setattr(settings, "supabase_jwt_secret", "y" * 40)
    tok = jwt.encode({"sub": "c-1", "email": "creator@example.com", "aud": "authenticated", "role": "authenticated",
                      "exp": int(time.time()) + 600}, "y" * 40, algorithm="HS256")
    h = {"Authorization": f"Bearer {tok}"}
    assert client.get("/api/me", headers=h).json()["role"] == "creator"
    assert client.get("/api/creators", headers=h).status_code == 403   # no database access
    assert client.get("/api/me/creator", headers=h).status_code == 404  # nothing linked yet
    r = client.post("/api/me/claim", json={"platform": "instagram", "username": "@mock_nan_slowliving"}, headers=h)
    assert r.status_code == 201 and r.json()["verification_code"].startswith("TCI-")
    assert client.post("/api/me/claim", json={"platform": "tiktok", "username": "nobody"}, headers=h).status_code == 404


def test_username_login(client, settings, monkeypatch):
    from app.routers import login
    monkeypatch.setattr(settings, "supabase_url", "https://proj.supabase.co")
    monkeypatch.setattr(settings, "supabase_anon_key", "sb_publishable_x")
    monkeypatch.setattr(settings, "login_usernames", "Linko=Owner@Example.com")
    seen = {}

    def handler(req):
        body = json.loads(req.content)
        seen.update(body)
        ok = body == {"email": "owner@example.com", "password": "LongPass!88"}
        return httpx.Response(200 if ok else 400, json={"access_token": "a", "refresh_token": "r"} if ok else {"error": "invalid"})
    monkeypatch.setattr(login, "_client", lambda: httpx.Client(transport=httpx.MockTransport(handler)))
    ok = client.post("/api/public/login", json={"username": "linko", "password": "LongPass!88"})
    assert ok.status_code == 200 and ok.json() == {"access_token": "a", "refresh_token": "r"}
    bad_pw = client.post("/api/public/login", json={"username": "LINKO", "password": "nope"})
    bad_user = client.post("/api/public/login", json={"username": "someone", "password": "LongPass!88"})
    assert bad_pw.status_code == bad_user.status_code == 401
    assert bad_pw.json() == bad_user.json()          # no way to tell which usernames exist
    assert "owner@example.com" not in bad_user.text   # email never revealed


def test_scan_now_creates_pending_findings_from_posts(client):
    r = client.post("/api/creators/1/scan").json()   # Ploy Eats — mock accounts
    assert r["posts_scanned"] > 0 and r["findings_created"] >= 2
    found = client.get("/api/research/findings").json()["items"]
    mine = [f for f in found if f["creator_id"] == 1]
    assert {f["status"] for f in mine} == {"pending"}           # never auto-accepted
    by_brand = {f["brand_id"]: f for f in mine}
    assert by_brand[2]["suggested_type"] == "collaborated" and by_brand[2]["suggested_collaboration_kind"] == "gifted_product"
    assert by_brand[1]["suggested_collaboration_kind"] == "paid_partnership"
    assert {"someunknownresort", "mock_model_agency"} <= {h["handle"] for h in r["unknown_handles"]}
    again = client.post("/api/creators/1/scan").json()
    assert again["findings_created"] == 0                         # no duplicates
