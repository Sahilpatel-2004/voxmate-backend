def test_health_endpoint(client):
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["provider"] == "twilio"
    assert body["configured"] is True


def test_assistant_config_requires_owner_auth(client):
    unauth = client.get("/api/assistant/config")
    assert unauth.status_code == 401

    auth = client.get(
        "/api/assistant/config",
        headers={"Authorization": "Bearer test-owner-secret-123"},
    )
    assert auth.status_code == 200
    data = auth.json()
    assert data["owner_name"] == "Sahil"
    assert data["default_language"] == "gu"
    assert "સાહિલ" in data["greeting_text"]
