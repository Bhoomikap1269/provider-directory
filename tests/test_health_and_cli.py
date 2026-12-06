from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app import cli


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_ready(client):
    assert client.get("/health/ready").json() == {"status": "ready"}


def test_ready_reports_database_down(client, monkeypatch):
    def broken(*_args, **_kwargs):
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    monkeypatch.setattr(Session, "execute", broken)
    res = client.get("/health/ready")
    assert res.status_code == 503


def test_cli_creates_a_working_key_and_revokes_it(client, capsys):
    assert cli.main(["create-key", "--name", "Acme Health", "--scope", "read"]) == 0
    raw = capsys.readouterr().out.strip().splitlines()[-1]
    assert raw.startswith("pd_")
    assert client.get("/v1/providers", headers={"X-API-Key": raw}).status_code == 200

    assert cli.main(["revoke-key", "--name", "Acme Health"]) == 0
    assert client.get("/v1/providers", headers={"X-API-Key": raw}).status_code == 401


def test_cli_revoke_unknown_name(capsys):
    assert cli.main(["revoke-key", "--name", "Nobody"]) == 1
    assert "No keys named Nobody" in capsys.readouterr().err
