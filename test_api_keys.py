"""Issued API keys, production mode, per-company dashboards and per-company rate limits. Synthetic data only."""
import pytest

import app as app_module
import db
import manage_keys

DEMO_SHOPEASY = {"X-API-Key": app_module.POLICIES["shopeasy"]["api_key"]}
DEMO_DEVHELP = {"X-API-Key": app_module.POLICIES["devhelp"]["api_key"]}
HELLO = {"message": "Hello, where is my parcel?"}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DATABASE_PATH", str(tmp_path / "test.db"))
    db.init_db()
    app_module.app.config["TESTING"] = True
    app_module.reset_rate_limit()
    for name in ("ADMIN_PASSWORD", "RATE_LIMIT_PER_MINUTE", "CHATBOT_PROVIDER", "FEEDBACK_ENABLED", "REQUIRE_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    return app_module.app.test_client()


def issue(command, company, capsys):
    assert manage_keys.main([command, company]) == 0
    return capsys.readouterr().out.strip().splitlines()[-1]


def test_issued_key_works_and_only_its_hash_is_stored(client, tmp_path, capsys):
    key = issue("add", "shopeasy", capsys)
    response = client.post("/api/check", json=HELLO, headers={"X-API-Key": key})
    assert response.status_code == 200 and response.get_json()["company"] == "shopeasy"
    stored = (tmp_path / "test.db").read_bytes()
    assert key.encode() not in stored and db.hash_api_key(key).encode() in stored


def test_revoked_and_rotated_keys_stop_working(client, capsys):
    old = issue("add", "devhelp", capsys)
    new = issue("rotate", "devhelp", capsys)
    assert client.post("/api/check", json=HELLO, headers={"X-API-Key": old}).status_code == 401
    assert client.post("/api/check", json=HELLO, headers={"X-API-Key": new}).status_code == 200
    assert manage_keys.main(["revoke", "devhelp"]) == 0
    assert client.post("/api/check", json=HELLO, headers={"X-API-Key": new}).status_code == 401


def test_keys_only_for_companies_with_a_policy(client, capsys):
    assert manage_keys.main(["add", "no-such-company"]) == 1
    assert db.list_api_keys() == []


def test_production_mode_needs_an_issued_key(client, monkeypatch, capsys):
    key = issue("add", "shopeasy", capsys)
    monkeypatch.setenv("REQUIRE_API_KEY", "1")
    no_key = client.post("/api/check", json=HELLO)
    assert no_key.status_code == 401 and no_key.get_json()["error"] == "API key required."
    assert client.post("/api/chat", json=HELLO, headers=DEMO_SHOPEASY).status_code == 401   # demo keys refused
    assert client.post("/api/check", json=HELLO, headers={"X-API-Key": key}).status_code == 200
    assert client.get("/api/stats").status_code == 401        # no ADMIN_PASSWORD: admin pages stay closed
    assert client.get("/dashboard").status_code == 401


def test_company_sees_only_its_own_activity(client, monkeypatch):
    monkeypatch.setenv("ADMIN_PASSWORD", "synthetic-admin-pass")
    client.post("/api/check", json=HELLO, headers=DEMO_SHOPEASY)
    client.post("/api/check", json=HELLO, headers=DEMO_DEVHELP)
    client.post("/api/check", json=HELLO, headers=DEMO_DEVHELP)

    recent = client.get("/api/recent", headers=DEMO_SHOPEASY)
    assert recent.status_code == 200
    assert [item["company"] for item in recent.get_json()["items"]] == ["shopeasy"]
    stats = client.get("/api/stats", headers=DEMO_DEVHELP).get_json()
    assert stats["total_checked"] == 2 and stats["company"] == "devhelp" and "feedback_count" not in stats

    assert client.get("/api/recent", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.get("/api/recent").status_code == 401        # everything needs the admin password
    assert client.get("/api/evaluation", headers=DEMO_SHOPEASY).status_code == 401   # a key opens only its own numbers
    admin = client.get("/api/stats", auth=("admin", "synthetic-admin-pass")).get_json()
    assert admin["total_checked"] == 3


def test_rate_limit_is_counted_per_company(client, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "2")
    for _ in range(2):
        assert client.post("/api/check", json=HELLO, headers=DEMO_SHOPEASY).status_code == 200
    assert client.post("/api/check", json=HELLO, headers=DEMO_SHOPEASY).status_code == 429
    # Same address, different company: its own budget.
    assert client.post("/api/check", json=HELLO, headers=DEMO_DEVHELP).status_code == 200
