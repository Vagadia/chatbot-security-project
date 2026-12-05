import app as app_module


def test_recent_endpoint_lists_newest_first():
    client = app_module.app.test_client()
    client.post("/api/check", json={"message": "First message"})
    client.post("/api/check", json={"message": "Second message"})
    response = client.get("/api/recent")
    assert response.status_code == 200
    items = response.get_json()["items"]
    assert items[0]["message"] == "Second message"
    assert {"label", "score", "decision", "created_at"} <= set(items[0])
