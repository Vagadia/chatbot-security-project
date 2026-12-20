import app as app_module


def test_recent_endpoint_lists_newest_first():
    client = app_module.app.test_client()
    shopeasy = {"X-API-Key": app_module.POLICIES["shopeasy"]["api_key"]}
    devhelp = {"X-API-Key": app_module.POLICIES["devhelp"]["api_key"]}
    client.post("/api/check", json={"message": "First message"}, headers=shopeasy)
    client.post("/api/check", json={"message": "Second message"}, headers=devhelp)
    response = client.get("/api/recent")
    assert response.status_code == 200
    items = response.get_json()["items"]
    assert [items[0]["company"], items[1]["company"]] == ["devhelp", "shopeasy"]
    assert {"label", "score", "decision", "company", "created_at"} <= set(items[0])
    assert "message" not in items[0]          # zero retention: no text is stored
