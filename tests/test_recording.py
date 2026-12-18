from services.recording_service import recording_service


def test_recording_completion_webhook(client):
    res = client.post(
        "/telephony/recording",
        data={
            "CallSid": "CA101",
            "RecordingSid": "RE101",
            "RecordingUrl": "https://api.twilio.com/fake/RE101",
            "RecordingDuration": "15",
            "RecordingStatus": "completed",
        },
    )
    assert res.status_code == 200
    assert "Thank you. Your message has been recorded." in res.text


def test_empty_and_failed_recordings_rejected():
    assert not recording_service.is_valid_recording(
        recording_id="RE_EMPTY",
        recording_url="https://example.com/rec.mp3",
        duration_seconds=0,
        status="completed",
    )
    assert not recording_service.is_valid_recording(
        recording_id="RE_FAIL",
        recording_url="https://example.com/rec.mp3",
        duration_seconds=12,
        status="failed",
    )


def test_duplicate_recording_events_detected(client):
    payload = {
        "CallSid": "CA202",
        "RecordingSid": "RE_DUP_1",
        "RecordingUrl": "https://api.twilio.com/fake/RE_DUP_1",
        "RecordingDuration": "10",
        "RecordingStatus": "completed",
    }
    first = client.post("/telephony/recording", data=payload)
    assert first.status_code == 200
    assert recording_service.is_duplicate_event("RE_DUP_1") is True
