# Greeting Audio Files

Place valid MP3 greeting recordings in this directory so the telephony provider plays natural prerecorded speech (especially recommended for Gujarati, where cloud `<Say>` TTS voices may be unavailable):

- `gujarati.mp3`
- `hindi.mp3`
- `english.mp3`

## Default Spoken Scripts

- **Gujarati (`gujarati.mp3`)**:
  “નમસ્તે, હું સાહિલનો ઓટોમેટિક આસિસ્ટન્ટ છું. સાહિલ અત્યારે વ્યસ્ત છે. તમે તમારો મેસેજ મને આપી શકો છો. હું સાહિલ સુધી પહોંચાડી દઈશ. તમારો મેસેજ રેકોર્ડ કરવાની પરવાનગી આપવા માટે એક દબાવો.”
- **Hindi (`hindi.mp3`)**:
  “नमस्ते, मैं साहिल का ऑटोमैटिक असिस्टेंट हूँ। साहिल अभी व्यस्त हैं। आप अपना संदेश मुझे बता सकते हैं। मैं आपका संदेश साहिल तक पहुँचा दूँगा। रिकॉर्डिंग की अनुमति देने के लिए एक दबाएँ।”
- **English (`english.mp3`)**:
  “Hello, I am Sahil's automatic assistant. Sahil is unavailable right now. You can leave your message with me, and I will pass it on to Sahil. Press one to consent to recording your message.”

## How to Generate Valid MP3s Locally (Example using `gTTS` or macOS `say` + `ffmpeg`)

Using Python `gTTS`:
```bash
pip install gTTS
python3 -c "from gtts import gTTS; gTTS('નમસ્તે, હું સાહિલનો ઓટોમેટિક આસિસ્ટન્ટ છું. સાહિલ અત્યારે વ્યસ્ત છે. તમે તમારો મેસેજ મને આપી શકો છો. હું સાહિલ સુધી પહોંચાડી દઈશ. તમારો મેસેજ રેકોર્ડ કરવાની પરવાનગી આપવા માટે એક દબાવો.', lang='gu').save('gujarati.mp3')"
python3 -c "from gtts import gTTS; gTTS('नमस्ते, मैं साहिल का ऑटोमैटिक असिस्टेंट हूँ। साहिल अभी व्यस्त हैं। आप अपना संदेश मुझे बता सकते हैं। मैं आपका संदेश साहिल तक पहुँचा दूँगा। रिकॉर्डिंग की अनुमति देने के लिए एक दबाएँ।', lang='hi').save('hindi.mp3')"
python3 -c "from gtts import gTTS; gTTS(\"Hello, I am Sahil's automatic assistant. Sahil is unavailable right now. You can leave your message with me, and I will pass it on to Sahil. Press one to consent to recording your message.\", lang='en').save('english.mp3')"
```

If an `.mp3` file is missing here, the backend automatically falls back to provider `<Say>` TTS where supported.
