# Iteration 16: STT with optional spoken-language hint (Voice Language feature) + TTS used as audio source.
import base64
import os

import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
EMAIL, PASSWORD = "delivered@resend.dev", "Passw0rd!"


@pytest.fixture(scope="module")
def headers():
    r = requests.post(f"{API}/auth/login", json={"email": EMAIL, "password": PASSWORD}, timeout=60)
    if r.status_code != 200:
        pytest.skip(f"login failed {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture(scope="module")
def audio(headers):
    # TTS-generated mp3 used as the recording
    r = requests.post(f"{API}/voice/tts", json={"text": "I open the wooden door and walk into the tavern.", "engine": "openai", "voice": "fable"},
                      headers=headers, timeout=120)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["format"] == "mp3" and isinstance(d["audio_base64"], str) and len(d["audio_base64"]) > 1000
    return base64.b64decode(d["audio_base64"])


def _stt(headers, audio, language=None):
    data = {"language": language} if language is not None else {}
    return requests.post(f"{API}/voice/stt", files={"file": ("action.mp3", audio, "audio/mpeg")}, data=data, headers=headers, timeout=120)


def test_stt_with_language_en(headers, audio):
    r = _stt(headers, audio, "en")
    assert r.status_code == 200, r.text
    assert "door" in r.json()["text"].lower()


def test_stt_auto_detect(headers, audio):
    r = _stt(headers, audio)
    assert r.status_code == 200, r.text
    assert "tavern" in r.json()["text"].lower()


def test_stt_empty_language_is_auto(headers, audio):
    r = _stt(headers, audio, "")
    assert r.status_code == 200, r.text
    assert isinstance(r.json()["text"], str) and r.json()["text"]


def test_stt_language_fr_accepted(headers, audio):
    r = _stt(headers, audio, "fr")
    assert r.status_code == 200, r.text
    assert isinstance(r.json()["text"], str)


@pytest.mark.parametrize("bad", ["french", "EN", "e", "en-US", "1a"])
def test_stt_invalid_language_400(headers, audio, bad):
    r = _stt(headers, audio, bad)
    assert r.status_code == 400, r.text
    assert "two-letter" in r.json()["detail"]


def test_stt_empty_file_400(headers):
    r = _stt(headers, b"", "en")
    assert r.status_code == 400


def test_stt_requires_auth(audio):
    r = requests.post(f"{API}/voice/stt", files={"file": ("a.mp3", audio, "audio/mpeg")}, data={"language": "en"}, timeout=60)
    assert r.status_code == 401
