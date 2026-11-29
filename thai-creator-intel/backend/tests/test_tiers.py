import pytest

from app.tiers import DEFAULT_TIERS, tier_for, validate_tiers


@pytest.mark.parametrize("followers,expected", [
    (0, None), (None, None), (1, "nano"), (10_000, "nano"), (10_001, "micro"), (100_000, "micro"),
    (100_001, "mid"), (500_000, "mid"), (500_001, "macro"), (1_000_000, "macro"), (1_000_001, "mega"),
])
def test_tier_boundaries(followers, expected):
    assert tier_for(followers, DEFAULT_TIERS) == expected


def test_invalid_tiers_rejected():
    with pytest.raises(ValueError):
        validate_tiers([{"tier": "a", "label": "A", "min": 5, "max": None}])          # must start at 1
    with pytest.raises(ValueError):
        validate_tiers([{"tier": "a", "label": "A", "min": 1, "max": 100},
                        {"tier": "b", "label": "B", "min": 50, "max": None}])          # overlap
    with pytest.raises(ValueError):
        validate_tiers([{"tier": "a", "label": "A", "min": 1, "max": 100}])           # last needs no max


def test_custom_thresholds_change_tiers_instantly(client):
    nan = client.get("/api/creators", params={"q": "mock_nan_slowliving"}).json()["items"][0]
    assert nan["followers"] == 640 and nan["tier"] == "nano"

    custom = [{"tier": "starter", "label": "Starter", "min": 1, "max": 999},
              {"tier": "nano", "label": "Nano", "min": 1000, "max": 10_000},
              {"tier": "rest", "label": "Everyone else", "min": 10_001, "max": None}]
    assert client.put("/api/settings/tiers", json=custom).status_code == 200

    nan = client.get("/api/creators", params={"q": "mock_nan_slowliving"}).json()["items"][0]
    assert nan["tier"] == "starter"
    assert client.get("/api/creators", params={"tier": "starter"}).json()["total"] == 1
    assert client.get("/api/creators", params={"tier": "micro"}).status_code == 422  # tier no longer exists


def test_bad_tier_update_returns_422(client):
    r = client.put("/api/settings/tiers", json=[{"tier": "x", "label": "X", "min": 2, "max": None}])
    assert r.status_code == 422
