def test_incoming_webhook_rejects_invalid_signature(client, fake_provider):
    fake_provider.reject_signature = True
    res = client.post(
        "/telephony/incoming",
        data={"CallSid": "CA999", "From": "+919876543210"},
    )
    assert res.status_code == 403


def test_incoming_webhook_returns_greeting_and_consent_instructions(client):
    res = client.post(
        "/telephony/incoming",
        data={"CallSid": "CA999", "From": "+919876543210"},
    )
    assert res.status_code == 200
    assert "application/xml" in res.headers["content-type"]
    assert '<Gather numDigits="1"' in res.text
    assert "/telephony/consent" in res.text


def test_consent_granted_starts_recording_with_beep(client):
    res = client.post(
        "/telephony/consent",
        data={"CallSid": "CA999", "Digits": "1"},
    )
    assert res.status_code == 200
    assert "<Record" in res.text
    assert 'playBeep="true"' in res.text
    assert 'maxLength="120"' in res.text


def test_consent_declined_or_timeout_does_not_record(client):
    declined = client.post(
        "/telephony/consent",
        data={"CallSid": "CA999", "Digits": "2"},
    )
    assert declined.status_code == 200
    assert "<Record" not in declined.text
    assert "<Hangup/>" in declined.text

    timeout = client.post(
        "/telephony/consent",
        data={"CallSid": "CA999", "Digits": ""},
    )
    assert timeout.status_code == 200
    assert "<Record" not in timeout.text
    assert "<Hangup/>" in timeout.text
