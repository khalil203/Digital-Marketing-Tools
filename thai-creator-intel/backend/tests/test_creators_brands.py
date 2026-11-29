from app.models import AuditLog


def new_creator(**over):
    body = {"name": "Test Creator", "username": "test_creator", "province": "Chiang Mai", "language": "th",
            "social_accounts": [{"platform": "instagram", "username": "@test_creator", "follower_count": 5000}]}
    body.update(over)
    return body


def test_create_creator_normalises_thai_province(client):
    r = client.post("/api/creators", json=new_creator(province="เชียงใหม่"))
    assert r.status_code == 201, r.json()
    c = r.json()
    assert c["province"] == "Chiang Mai" and c["region"] == "Northern"
    assert c["tier"] == "nano" and c["followers"] == 5000
    assert c["social_accounts"][0]["username"] == "test_creator"  # "@" stripped


def test_creator_validation(client):
    assert client.post("/api/creators", json=new_creator(province="Atlantis")).status_code == 422
    assert client.post("/api/creators", json=new_creator(region="Southern")).status_code == 422  # CM is Northern
    assert client.post("/api/creators", json=new_creator(nationality="Thai")).status_code == 422  # no source
    assert client.post("/api/creators", json=new_creator()).status_code == 201
    ok = new_creator(username="t2", nationality="Thai", nationality_source="Creator-submitted form, 2026-11-01",
                     social_accounts=[])
    assert client.post("/api/creators", json=ok).status_code == 201
    assert client.post("/api/creators", json=new_creator()).status_code == 409  # same IG account again


def test_same_username_allowed_on_different_platforms(client):
    cid = client.post("/api/creators", json=new_creator()).json()["id"]
    r = client.post(f"/api/creators/{cid}/social-accounts",
                    json={"platform": "tiktok", "username": "test_creator", "follower_count": 90_000})
    assert r.status_code == 201
    detail = client.get(f"/api/creators/{cid}").json()
    assert detail["platforms"] == ["instagram", "tiktok"] and detail["tier"] == "micro"


def test_search_filters(client):
    assert client.get("/api/creators").json()["total"] == 16
    assert client.get("/api/creators", params={"region": "Northeastern"}).json()["total"] == 3
    assert client.get("/api/creators", params={"platform": "youtube"}).json()["total"] == 6
    assert client.get("/api/creators", params={"tier": "nano"}).json()["total"] == 5
    assert client.get("/api/creators", params={"min_followers": 500_001}).json()["total"] == 3
    assert client.get("/api/creators", params={"q": "korat"}).json()["total"] == 1
    assert client.get("/api/creators", params={"min_engagement": 8}).json()["total"] == 4
    no_contact = client.get("/api/creators", params={"has_business_contact": False}).json()["total"]
    assert no_contact == 5
    collab = client.get("/api/creators", params={"brand_id": 1, "relationship_type": "collaborated"}).json()
    assert [c["username"] for c in collab["items"]] == ["mock_nongfah_beauty"]


def test_sorting_and_pagination(client):
    page1 = client.get("/api/creators", params={"page_size": 5, "sort": "-followers"}).json()
    page2 = client.get("/api/creators", params={"page_size": 5, "page": 2, "sort": "-followers"}).json()
    f = [c["followers"] for c in page1["items"] + page2["items"]]
    assert f == sorted(f, reverse=True) and len(f) == 10 and page1["total"] == 16
    assert client.get("/api/creators", params={"sort": "nonsense"}).status_code == 422


def test_csv_export(client):
    r = client.get("/api/creators/export.csv", params={"region": "Bangkok"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    lines = r.text.strip().splitlines()
    assert lines[0].startswith("﻿id,data_label,name")
    assert len(lines) == 1 + 3  # header + 3 Bangkok creators


def test_only_business_contacts_with_sources(client):
    ok = {"contact_type": "business_email", "contact_value": "work@x.example.com",
          "source_url": "https://example.com/bio", "verification_status": "verified"}
    r = client.post("/api/creators/1/contacts", json=ok)
    assert r.status_code == 201 and r.json()["last_verified_at"]
    assert client.post("/api/creators/1/contacts", json=ok | {"contact_type": "personal_phone"}).status_code == 422
    assert client.post("/api/creators/1/contacts",
                       json={k: v for k, v in ok.items() if k != "source_url"}).status_code == 422


def test_estimated_reach_cannot_be_labelled_verified(client):
    r = client.post("/api/creators/1/metrics", json={"estimated_reach": 1000, "data_label": "verified"})
    assert r.status_code == 422
    assert client.post("/api/creators/1/metrics",
                       json={"estimated_reach": 1000, "data_label": "estimated"}).status_code == 201


def test_brand_crud(client):
    r = client.post("/api/brands", json={"brand_name": "Test Brand", "website": "https://test.example.com",
                                         "social_accounts": [{"platform": "instagram", "username": "testbrand"}]})
    assert r.status_code == 201
    bid = r.json()["id"]
    assert client.post("/api/brands", json={"brand_name": "Test Brand"}).status_code == 409
    assert client.patch(f"/api/brands/{bid}", json={"country": "Thailand"}).json()["country"] == "Thailand"
    assert client.get("/api/brands", params={"q": "test brand"}).json()["total"] == 1
    assert client.post("/api/brands", json={"brand_name": "X", "category_id": 1}).status_code == 422  # creator cat
    assert client.delete(f"/api/brands/{bid}").status_code == 204
    assert client.get(f"/api/brands/{bid}").status_code == 404


def test_delete_creator_cascades(client, db):
    assert client.get("/api/relationships", params={"creator_id": 1}).json()["total"] > 0
    assert client.delete("/api/creators/1").status_code == 204
    assert client.get("/api/creators/1").status_code == 404
    assert client.get("/api/relationships", params={"creator_id": 1}).json()["total"] == 0


def test_writes_are_audit_logged(client, db):
    client.post("/api/creators", json=new_creator())
    db.expire_all()
    log = db.query(AuditLog).filter_by(action="create", entity_type="creator").one()
    assert log.user_id == "dev-super-admin"


def test_dashboard_stats(client):
    s = client.get("/api/dashboard/stats").json()
    assert s["total_creators"] == 16 and s["total_brands"] == 8
    assert sum(s["creators_by_tier"].values()) == 16
    assert s["creators_by_tier"] == {"nano": 5, "micro": 4, "mid": 4, "macro": 2, "mega": 1}
    assert s["verified_follows"] == 1
    assert s["confirmed_collaborations"] == 4
    assert s["pending_verification"] == 4
    assert s["creators_by_data_label"] == {"mock": 16}


def test_categories_admin(client):
    assert client.post("/api/categories", json={"name": "Pets", "kind": "brand"}).status_code == 201
    assert client.post("/api/categories", json={"name": "Pets", "kind": "brand"}).status_code == 409
    assert any(c["name"] == "Pets" for c in client.get("/api/categories", params={"kind": "brand"}).json())


def test_reference_data(client):
    data = client.get("/api/reference/provinces").json()
    assert len(data["provinces"]) == 77
    assert {p["region"] for p in data["provinces"]} == set(data["regions"])
