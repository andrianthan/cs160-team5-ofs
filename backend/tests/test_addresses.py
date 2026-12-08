import pytest
import requests
from unittest.mock import patch

from app.blueprints.addresses import inside_delivery_zone

INSIDE = {"lat": 37.3355, "lng": -121.8907, "place_name": "200 S Market St, San Jose, CA"}
OUTSIDE = {"lat": 37.3900, "lng": -121.9500, "place_name": "Somewhere far away, San Jose, CA"}


def test_inside_delivery_zone_true_for_downtown_point():
    assert inside_delivery_zone(INSIDE) is True


def test_inside_delivery_zone_false_for_point_outside():
    assert inside_delivery_zone(OUTSIDE) is False


def test_validate_rejects_empty_address(client):
    resp = client.post("/api/addresses/validate", json={"address": ""})
    assert resp.status_code == 400
    assert resp.get_json()["error"] == "invalid_address"


def test_validate_rejects_missing_address_field(client):
    resp = client.post("/api/addresses/validate", json={})
    assert resp.status_code == 400


@patch("app.blueprints.addresses.geocode")
def test_validate_accepts_address_inside_zone(mock_geocode, client):
    client.application.config["MAPBOX_ACCESS_TOKEN"] = "test-token"
    mock_geocode.return_value = INSIDE

    resp = client.post("/api/addresses/validate", json={"address": "200 S Market St"})

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["valid"] is True
    assert body["lat"] == INSIDE["lat"]
    assert body["lng"] == INSIDE["lng"]


@patch("app.blueprints.addresses.geocode")
def test_validate_rejects_address_outside_zone(mock_geocode, client):
    client.application.config["MAPBOX_ACCESS_TOKEN"] = "test-token"
    mock_geocode.return_value = OUTSIDE

    resp = client.post("/api/addresses/validate", json={"address": "Somewhere far away"})

    assert resp.status_code == 422
    assert resp.get_json()["error"] == "OUTSIDE_DELIVERY_ZONE"


@patch("app.blueprints.addresses.geocode")
def test_validate_returns_404_when_geocode_finds_nothing(mock_geocode, client):
    client.application.config["MAPBOX_ACCESS_TOKEN"] = "test-token"
    mock_geocode.return_value = None



    resp = client.post("/api/addresses/validate", json={"address": "asdkfjaslkdjf"})

    assert resp.status_code == 404
    assert resp.get_json()["error"] == "ADDRESS_NOT_FOUND"


@pytest.mark.parametrize(
    "name,lat,lng,expected",
    [
        ("San Jose City Hall", 37.3377, -121.8863, True),
        ("St James Park", 37.3393, -121.8895, True),
        ("SAP Center", 37.3328, -121.9010, True),
        ("Diridon Station", 37.3299, -121.9025, True),
        ("Santana Row", 37.3209, -121.9478, False),
        ("San Francisco", 37.7749, -122.4194, False),
        ("Palo Alto", 37.4419, -122.1430, False),
    ],
)
def test_delivery_zone_landmarks(name, lat, lng, expected):
    assert inside_delivery_zone({"lat": lat, "lng": lng}) is expected, name


@patch("app.blueprints.addresses.requests.get")
def test_validate_returns_503_when_mapbox_not_configured(mock_get, client):
    client.application.config["MAPBOX_ACCESS_TOKEN"] = ""

    resp = client.post(
        "/api/addresses/validate",
        json={"address": "200 S Market St"}
    )

    assert resp.status_code == 503
    assert resp.get_json()["error"] == "ADDRESS_VALIDATION_UNAVAILABLE"
    assert "temporarily unavailable" in resp.get_json()["message"]

    mock_get.assert_not_called()


def test_validate_empty_address_without_mapbox(client):
    client.application.config["MAPBOX_ACCESS_TOKEN"] = ""

    resp = client.post(
        "/api/addresses/validate",
        json={"address": ""}
    )

    assert resp.status_code == 400
    assert resp.get_json()["error"] == "invalid_address"


def mapbox_answers(status, body=b"{}"):
    resp = requests.Response()
    resp.status_code, resp._content = status, body
    return resp


@pytest.mark.parametrize("answer", [
    requests.ConnectionError("down"), requests.Timeout("slow"),
    mapbox_answers(401), mapbox_answers(429), mapbox_answers(500), mapbox_answers(200, b"<html>"),
])
def test_validate_returns_503_when_mapbox_cannot_answer(client, answer):
    """A real address must not be called wrong because Mapbox is down or rejected our key."""
    client.application.config["MAPBOX_ACCESS_TOKEN"] = "test-token"
    with patch("app.blueprints.addresses.requests.get", side_effect=[answer]):
        resp = client.post("/api/addresses/validate", json={"address": "200 S Market St"})
    assert resp.status_code == 503 and resp.get_json()["error"] == "ADDRESS_VALIDATION_UNAVAILABLE"


@pytest.mark.parametrize("answer", [mapbox_answers(422), mapbox_answers(200, b'{"features": []}')])
def test_validate_returns_404_when_mapbox_has_no_match(client, answer):
    client.application.config["MAPBOX_ACCESS_TOKEN"] = "test-token"
    with patch("app.blueprints.addresses.requests.get", side_effect=[answer]):
        resp = client.post("/api/addresses/validate", json={"address": "asdf"})
    assert resp.status_code == 404 and resp.get_json()["error"] == "ADDRESS_NOT_FOUND"


def test_validate_asks_mapbox_once(client):
    client.application.config["MAPBOX_ACCESS_TOKEN"] = "test-token"
    found = mapbox_answers(200, b'{"features": [{"center": [-121.889, 37.333], "place_name": "150 S 1st St"}]}')
    with patch("app.blueprints.addresses.requests.get", return_value=found) as get:
        assert client.post("/api/addresses/validate", json={"address": "150 S 1st St"}).status_code == 200
    assert get.call_count == 1
