"""The most important rules: evidence must support the relationship type."""
import pytest

from app.schemas import RelationshipIn
from app.seed import RELATIONSHIPS
from app.services import validate_relationship


def payload(rtype, etype, kind=None, perm="public", status="needs_review", conf=0.7, creator_id=1, brand_id=1):
    return {
        "creator_id": creator_id, "brand_id": brand_id, "relationship_type": rtype, "collaboration_kind": kind,
        "confidence": conf, "verification_status": status,
        "evidence": {"source_url": "https://example.com/post/1", "source_platform": "instagram",
                     "evidence_type": etype, "evidence_excerpt": "Test evidence excerpt", "permission_status": perm},
    }


@pytest.mark.parametrize("body,reason", [
    (payload("collaborated", "tag_or_mention", "paid_partnership"), "a mention is not a collaboration"),
    (payload("follows", "tag_or_mention"), "a tag is not a follow"),
    (payload("follows", "verified_follow_data", perm="public"), "follow needs consent or licensed provider"),
    (payload("wishlist", "tag_or_mention"), "a mention is not a wish"),
    (payload("wishlist", "verified_follow_data", perm="licensed_provider"), "a follow is not a wish"),
    (payload("collaborated", "gifted_product", "paid_partnership"), "gifted is not paid"),
    (payload("collaborated", "affiliate_content", "paid_partnership"), "affiliate is not paid"),
    (payload("collaborated", "event_participation", "brand_ambassador"), "event is not ambassador"),
    (payload("collaborated", "sponsored_post", None), "collab needs a kind"),
    (payload("mentioned", "tag_or_mention", "paid_partnership"), "kind only for collabs"),
    (payload("mentioned", "tag_or_mention", status="confirmed", conf=0.5), "confirmed needs >= 0.8"),
])
def test_unsupported_relationships_rejected(client, body, reason):
    r = client.post("/api/relationships", json=body)
    assert r.status_code == 422, reason


def test_valid_relationships_accepted(client):
    ok = [
        payload("mentioned", "tag_or_mention"),
        payload("collaborated", "paid_partnership_label", "paid_partnership", conf=0.9, status="confirmed"),
        payload("collaborated", "gifted_product", "gifted_product"),
        payload("follows", "creator_authorized_data", perm="consented", conf=0.95, status="confirmed"),
        payload("wishlist", "interview_statement"),
    ]
    for body in ok:
        r = client.post("/api/relationships", json=body)
        assert r.status_code == 201, r.json()
        data = r.json()
        assert data["evidence"]["source_url"] == "https://example.com/post/1"
        assert data["evidence"]["evidence_excerpt"]


def test_evidence_is_required(client):
    body = payload("mentioned", "tag_or_mention")
    del body["evidence"]
    assert client.post("/api/relationships", json=body).status_code == 422
    body = payload("mentioned", "tag_or_mention")
    body["evidence"]["source_url"] = "not a url"
    assert client.post("/api/relationships", json=body).status_code == 422


def test_every_seed_relationship_obeys_the_rules():
    for (_u, _b, rtype, kind, etype, conf, status, perm, excerpt) in RELATIONSHIPS:
        p = RelationshipIn(**payload(rtype, etype, kind, perm, status, conf))
        validate_relationship(p)  # raises if any mock record breaks a rule


def test_verify_workflow_and_follow_guard(client):
    rel = client.post("/api/relationships", json=payload("mentioned", "tag_or_mention", conf=0.6)).json()
    r = client.post(f"/api/relationships/{rel['id']}/verify", json={"verification_status": "confirmed"})
    assert r.status_code == 422  # confidence too low to confirm
    r = client.post(f"/api/relationships/{rel['id']}/verify",
                    json={"verification_status": "confirmed", "confidence": 0.9, "notes": "Checked source"})
    assert r.status_code == 200
    assert r.json()["verification_status"] == "confirmed" and r.json()["last_verified_at"]
    assert r.json()["evidence"]["verification_status"] == "confirmed"


def test_brand_page_keeps_types_separate(client):
    data = client.get("/api/brands/1/creators").json()
    assert set(data["observed"]) == {"follows", "collaborated", "wishlist", "mentioned"}
    for rtype, items in data["observed"].items():
        assert all(i["relationship_type"] == rtype for i in items)
    assert data["ai_recommendations"]["items"] == []  # predictions never mixed with observed facts


def test_delete_relationship_removes_orphan_evidence(client, db):
    from app.models import Evidence
    rel = client.post("/api/relationships", json=payload("mentioned", "tag_or_mention")).json()
    ev_id = rel["evidence"]["id"]
    assert client.delete(f"/api/relationships/{rel['id']}").status_code == 204
    db.expire_all()
    assert db.get(Evidence, ev_id) is None
