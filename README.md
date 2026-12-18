# VoxMate Automatic Call Assistant — Stateless Python FastAPI Backend

This service is a **stateless, database-free** FastAPI backend designed specifically for the existing **VoxMate** Flutter app (`Dart + GetX + SQFlite`).

- **No Python database**: Zero MongoDB, Firebase, PostgreSQL, MySQL, Supabase, Redis, or duplicate SQLite DBs. All permanent call history, contacts, voice message metadata, and downloaded `.mp3`/`.wav` audio files live inside the Flutter app's existing `voxmate.db` SQFlite database and private application storage.
- **No conversational AI / LLMs**: Zero Gemini or OpenAI dependencies. The service plays your configured Gujarati / Hindi / English greeting, asks the caller to press `1` to grant recording consent, plays a beep, collects a voice message up to `MAX_RECORDING_SECONDS` (default 120s), plays the closing message, and streams authorized recordings directly from the telephony provider to your phone.
- **Security**: Telephony provider master secrets stay strictly in server environment variables. The Flutter app pairs with the server using `OWNER_API_SECRET` stored in `FlutterSecureStorage`.

---

## 1. Telephony Feasibility & Indian Carrier (Jio / Airtel / Vi) Analysis

| Capability | Classification | Engineering Reality |
| --- | --- | --- |
| Answering normal cellular SIM calls in Python/Flutter | **Not supported** | Mobile OSes block third-party apps from injecting audio into or recording ordinary cellular PSTN voice channels directly. |
| Conditional call forwarding when unanswered | **Supported via carrier GSM MMI codes** | Owner's phone rings normally first. Only if unanswered after the carrier's nearest supported timeout (requested `15s`) does the carrier forward to your provider DID. |
| Indian mobile & **Jio** forwarding compatibility | **Provider-dependent** | Many international virtual numbers (including foreign Twilio numbers) are blocked or billed/rejected by Indian carrier forwarding rules, especially **Jio (`*403*<number>`)**. For production Indian forwarding, use an Indian `+91` virtual DID (`Exotel` or India-enabled provider). |
| Custom Gujarati greeting playback | **Prerecorded MP3 recommended** | Provider `<Say>` TTS reliably supports English and Hindi, while Gujarati TTS is often missing or robotic. Supply `greetings/gujarati.mp3` so `GreetingService` plays natural audio via `<Play>`. |
| DTMF consent (`Press 1`) & beep recording | **Fully supported by telephony provider** | Implemented via `/telephony/incoming` and `/telephony/consent` webhooks (`TwilioTelephonyProvider` & `ExotelTelephonyProvider`). |
| Original caller number & deletion | **Supported when forwarded intact** | Provider supplies `From` (caller) and `RecordingSid`/`RecordingUrl`. `DELETE /Recordings/...` runs **only** after Flutter sends `POST /api/messages/{id}/ack` following verified local SQFlite persistence (and only if `DELETE_REMOTE_AFTER_SYNC=true`). |

> **Ring Timeout Note**: While `REQUESTED_RING_TIMEOUT=15` is configured, carriers decide actual ring forwarding intervals (commonly 15s, 20s, 25s, or 30s). Carrier forwarding is **always** initiated explicitly by the user via the dialer confirmation dialog inside VoxMate—never silently.

---

## 2. Architecture & Endpoints

```
Incoming Caller ──▶ Owner SIM rings (~15s) ──(answered by owner)──▶ Normal call (assistant inactive)
                          │
                    (no answer after timeout)
                          ▼
               Carrier Conditional Forward
                          ▼
         Cloud Telephony DID (Exotel / Twilio)
            ├── POST /telephony/incoming   ──▶ Validates signature, plays greeting + asks "Press 1"
            ├── POST /telephony/consent    ──▶ Checks Digits=="1"; starts beep + 120s recording (else hangs up)
            └── POST /telephony/recording  ──▶ Deduplicates, validates >=2s non-empty recording
                          │
      Flutter VoxMate App (Dio + Bearer OWNER_API_SECRET)
            ├── GET  /api/messages             ──▶ Lists pending/available provider recordings
            ├── GET  /api/messages/{id}/audio  ──▶ Streams audio bytes directly from provider
            └── POST /api/messages/{id}/ack    ──▶ Idempotent ack; deletes remote only if enabled
```

Other endpoints:
- `GET /health` — Unauthenticated liveness/provider configuration health check.
- `GET /api/assistant/config` — Owner-authenticated greeting, language, timeout, and audio status.
- `GET /greetings/{filename}` — Serves real prerecorded `.mp3` files from `greetings/` (see `greetings/README.md`).

---

## 3. Local MacBook Setup

### Prerequisites
- macOS with Python **3.11+** (also tested compatible with Python 3.9+)
- Optional public HTTPS tunnel tool (`ngrok` or `cloudflared`) for live telephony webhook callbacks

### Steps

1. **Create and activate a Python virtual environment**
   ```bash
   cd backend
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and fill in:
   - `OWNER_API_SECRET` (generate a strong random token: `python3 -c "import secrets; print(secrets.token_urlsafe(32))"`)
   - `TELEPHONY_PROVIDER` (`exotel` for Indian +91 DID or `twilio`)
   - `TELEPHONY_ACCOUNT_ID`, `TELEPHONY_AUTH_TOKEN`, `TELEPHONY_PHONE_NUMBER`
   - Optional: place real `gujarati.mp3`, `hindi.mp3`, `english.mp3` into `backend/greetings/` (instructions in `greetings/README.md`).

4. **Start FastAPI with Uvicorn**
   ```bash
   uvicorn main:app --host 0.0.0.0 --port 8000 --reload
   ```

5. **Test Swagger Documentation & Health**
   - Open `http://127.0.0.1:8000/docs` in your browser.
   - Verify `GET /health` returns `{"status": "ok", ...}`.

6. **Run Automated Unit & API Tests**
   ```bash
   pytest -v
   ```

7. **Create a Public HTTPS Tunnel (for Real Telephony Webhooks)**
   ```bash
   ngrok http 8000
   ```
   Copy the `https://<subdomain>.ngrok-free.app` URL into `.env` as `PUBLIC_BASE_URL`, restart Uvicorn, and configure your telephony provider's Incoming Call Voice Webhook URL to:
   ```
   https://<your-public-domain>/telephony/incoming
   ```

8. **Connect Flutter VoxMate App**
   - **Android Emulator**: Open **Assistant & Forwarding -> Python FastAPI Backend**, enter `http://10.0.2.2:8000` and your `OWNER_API_SECRET`, tap **Verify Backend** -> **Save Backend Config**.
   - **Physical Android Phone (same Wi-Fi or via ngrok)**: Use `http://<your-macbook-lan-ip>:8000` or your `https://...ngrok-free.app` URL and the same `OWNER_API_SECRET`.

---

## 4. Local Simulation vs. Physical Two-Phone Testing

- **Local Simulation (Swagger / `pytest`)**: Verifies auth, webhook XML generation, consent branching, message listing, audio streaming, and ack without an active SIM forward. Does **not** prove carrier forwarding works.
- **Physical Two-Phone Verification Checklist**:
  1. **Owner answers before timeout**: Call owner's phone from Phone B and answer in < 10s -> VoxMate assistant does not activate.
  2. **Owner does not answer**: Call owner's phone and let ring past carrier timeout -> Carrier forwards to provider DID.
  3. **Greeting playback**: Caller on Phone B hears full greeting in Gujarati/Hindi/English.
  4. **Consent granted**: Caller presses `1` -> Hears beep and speaks a message.
  5. **Consent declined / timeout**: Caller presses `2` or nothing -> Call ends politely with zero recording created.
  6. **Flutter download & SQFlite persistence**: Open VoxMate (or wait for Workmanager / resume sync) -> Audio downloads via `/api/messages/{id}/audio` into `voxmate/recordings/YYYY/MM/`, `call_history` and `voice_messages` update in `voxmate.db`, and contact name resolves from local contacts.
  7. **Offline playback**: Enable Airplane Mode on owner's phone -> Previously downloaded voice message plays seamlessly offline via `JustAudio`.
  8. **Duplicate prevention**: Tap Sync repeatedly -> Same `provider_recording_id` is never inserted twice.
  9. **Server restart resilience**: Restart `uvicorn` while unacknowledged messages remain on provider -> Next sync still retrieves them via provider REST API (`GET /api/messages`).
  10. **App closed during call**: Force-close VoxMate -> Provider still answers forwarded call and records message; opening VoxMate downloads it automatically.
  11. **Remote delete policy**: With `DELETE_REMOTE_AFTER_SYNC=true`, confirm provider recording is removed only after local save + `POST /api/messages/{id}/ack`.

---

## 5. Production Deployment

Because telephony webhooks arrive asynchronously whenever a caller reaches your voicemail 24/7, **an always-on HTTPS host is required** (free tiers that spin down after inactivity may drop the first webhook or exceed carrier webhook timeouts).

### Option A: Docker (any container host)
```bash
cd backend
docker build -t voxmate-backend .
docker run -d -p 8000:8000 --env-file .env voxmate-backend
```

### Option B: Render / Railway
1. Connect your repository with root directory set to `backend`.
2. Build Command: `pip install -r requirements.txt` (or use `backend/Dockerfile`).
3. Start Command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
4. Add all `.env` variables in the platform dashboard (`PUBLIC_BASE_URL` = your assigned `https://...` URL).
5. Health Check Path: `/health`.
6. Upgrade to an always-on instance plan for 24-hour call reliability.

### Option C: Linux VPS (Ubuntu + systemd + Nginx + Let's Encrypt)
1. Clone `backend/` to `/opt/voxmate-backend`, create `.venv`, install `requirements.txt`, and populate `/opt/voxmate-backend/.env`.
2. Create `/etc/systemd/system/voxmate.service`:
   ```ini
   [Unit]
   Description=VoxMate FastAPI Call Assistant Backend
   After=network.target

   [Service]
   User=www-data
   WorkingDirectory=/opt/voxmate-backend
   EnvironmentFile=/opt/voxmate-backend/.env
   ExecStart=/opt/voxmate-backend/.venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000 --workers 2
   Restart=always

   [Install]
   WantedBy=multi-user.target
   ```
3. Enable & start: `sudo systemctl enable --now voxmate`.
4. Reverse-proxy port `443` with Nginx + Certbot (`certbot --nginx`) to `http://127.0.0.1:8000` so webhooks and Flutter traffic run over HTTPS.
