import os
from config.settings import get_settings


def test_messages_require_authentication(client):
    assert client.get("/api/messages").status_code == 401
    assert client.get("/api/messages/RE001").status_code == 401
    assert client.get("/api/messages/RE001/audio").status_code == 401
    assert client.post("/api/messages/RE001/ack").status_code == 401

    wrong = client.get(
        "/api/messages",
        headers={"Authorization": "Bearer wrong-secret"},
    )
    assert wrong.status_code == 401


def test_list_and_single_message_fields_with_null_unavailable(client):
    headers = {"Authorization": "Bearer test-owner-secret-123"}
    res = client.get("/api/messages?limit=10&offset=0", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 2
    first, second = body["messages"]
    assert first["provider_recording_id"] == "RE001"
    assert first["caller_number"] == "+919876543210"
    assert first["caller_name"] is None
    assert second["caller_number"] is None
    assert second["download_endpoint"] == "/api/messages/RE002/audio"

    single = client.get("/api/messages/RE001", headers=headers)
    assert single.status_code == 200
    assert single.json()["recording_duration_seconds"] == 18

    missing = client.get("/api/messages/RE_DOES_NOT_EXIST", headers=headers)
    assert missing.status_code == 404


def test_audio_streaming_authorized(client):
    headers = {"Authorization": "Bearer test-owner-secret-123"}
    res = client.get("/api/messages/RE001/audio", headers=headers)
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("audio/mpeg")
    assert len(res.content) > 512


def test_ack_idempotency_and_optional_remote_deletion(client, fake_provider, monkeypatch):
    headers = {"Authorization": "Bearer test-owner-secret-123"}

    # First with DELETE_REMOTE_AFTER_SYNC=false
    ack1 = client.post("/api/messages/RE001/ack", headers=headers)
    assert ack1.status_code == 200
    assert ack1.json()["acknowledged"] is True
    assert ack1.json()["remote_deleted"] is False
    assert "RE001" not in fake_provider.deleted_ids

    # Idempotent second ack
    ack1_again = client.post("/api/messages/RE001/ack", headers=headers)
    assert ack1_again.status_code == 200

    # Now with DELETE_REMOTE_AFTER_SYNC=true
    monkeypatch.setenv("DELETE_REMOTE_AFTER_SYNC", "true")
    get_settings.cache_clear()
    ack2 = client.post("/api/messages/RE002/ack", headers=headers)
    assert ack2.status_code == 200
    assert ack2.json()["remote_deleted"] is True
    assert "RE002" in fake_provider.deleted_ids

    # Reset env
    os.environ["DELETE_REMOTE_AFTER_SYNC"] = "false"
    get_settings.cache_clear()


def test_provider_api_error_returns_502(client, fake_provider):
    fake_provider.raise_http_error = True
    headers = {"Authorization": "Bearer test-owner-secret-123"}
    res = client.get("/api/messages", headers=headers)
    assert res.status_code == 502
