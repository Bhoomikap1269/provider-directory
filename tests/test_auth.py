from tests.conftest import provider_payload


def test_missing_key_is_401(client):
    res = client.get("/v1/providers")
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "unauthorized"


def test_unknown_key_is_401(client):
    assert client.get("/v1/providers", headers={"X-API-Key": "nope"}).status_code == 401


def test_revoked_key_is_401(client, revoked_headers):
    res = client.get("/v1/providers", headers=revoked_headers)
    assert res.status_code == 401
    assert "revoked" in res.json()["error"]["message"]


def test_read_key_cannot_write(client, read_headers):
    res = client.post("/v1/providers", headers=read_headers, json=provider_payload())
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "forbidden"


def test_write_key_can_read(client, write_headers):
    assert client.get("/v1/providers", headers=write_headers).status_code == 200
