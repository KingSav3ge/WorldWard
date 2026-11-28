"""Kling v3 image-to-video through the Emergent Universal Key (fal.ai queue inference).

Fal Universal Key supports queue inference through the Emergent proxy only, not Fal Platform APIs.
"""
import os
import time
from typing import Any
from urllib.parse import urlparse

import requests

EMERGENT_LLM_KEY = os.environ["EMERGENT_LLM_KEY"]
INTEGRATION_PROXY_BASE = os.environ.get("INTEGRATION_PROXY_URL", "https://integrations.emergentagent.com").rstrip("/")
CONTROL_BASE = f"{INTEGRATION_PROXY_BASE}/api/v1/fal"
PUBLIC_QUEUE_BASE = f"{CONTROL_BASE}/queue"
QUEUE_ORIGIN = "https://queue.fal.run"
VIDEO_ENDPOINT = "fal-ai/kling-video/v3/standard/image-to-video"


class UniversalMediaError(Exception):
    pass


class InsufficientCreditsError(UniversalMediaError):
    pass


def _headers(extra=None) -> dict:
    h = {"Authorization": f"Bearer {EMERGENT_LLM_KEY}", "Content-Type": "application/json"}
    if os.environ.get("job_id"):
        h["X-App-ID"] = h["X-Job-ID"] = os.environ["job_id"]
    if os.environ.get("run_id"):
        h["X-Environment-ID"] = os.environ["run_id"]
    return {**h, **(extra or {})}


def _trusted(value: str) -> str:
    c, q = urlparse(value), urlparse(PUBLIC_QUEUE_BASE)
    if c.scheme != q.scheme or c.netloc != q.netloc or c.username or c.password or c.fragment \
            or not c.path.startswith(q.path.rstrip("/") + "/"):
        raise UniversalMediaError("Proxy returned an untrusted media queue URL")
    return value


def _get(url: str, timeout: int, deadline: float) -> requests.Response:
    delay = 1
    for attempt in range(5):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise UniversalMediaError("Timed out waiting for media generation")
        try:
            return requests.get(url, headers=_headers(), timeout=min(timeout, remaining))
        except (requests.ConnectTimeout, requests.ReadTimeout, requests.ConnectionError) as exc:
            if attempt == 4:
                raise UniversalMediaError("Media polling failed after network errors") from exc
            time.sleep(max(0, min(delay, deadline - time.monotonic())))
            delay *= 2
    raise AssertionError("unreachable")


def run_media_generation(endpoint_id: str, payload: dict, timeout_seconds: int = 900) -> dict[str, Any]:
    r = requests.post(f"{CONTROL_BASE}/proxy", headers=_headers({"X-Fal-Target-Url": f"{QUEUE_ORIGIN}/{endpoint_id}"}),
                      json=payload, timeout=60)
    if r.status_code == 402:
        raise InsufficientCreditsError("Insufficient Universal Key credits for this generation")
    r.raise_for_status()
    sub = r.json()
    status_url, response_url = _trusted(sub["status_url"]), _trusted(sub["response_url"])
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        s = _get(status_url, 30, deadline)
        s.raise_for_status()
        body = s.json()
        st = (body.get("status") or "").upper()
        if st in {"COMPLETED", "OK"}:
            if body.get("error"):
                raise UniversalMediaError(f"Media generation failed: {body['error']}")
            res = _get(response_url, 60, deadline)
            res.raise_for_status()
            return res.json()
        if st in {"FAILED", "CANCELLED", "CANCELED", "ERROR"}:
            raise UniversalMediaError(f"Media generation failed: {st}")
        time.sleep(3)
    raise UniversalMediaError("Timed out waiting for media generation")


STYLES = {
    "painted": "Keep the exact painted look of the image: brush texture, pigments and composition. Gentle, slow motion only.",
    "cinematic": "Realistic cinematic film look, natural light, shallow depth of field, slow camera move.",
}


def animate_image(image_data_url: str, moment: str, style: str) -> bytes:
    """Return mp4 bytes for a 5-second clip that animates the given still. Adds no new events."""
    prompt = (f"{STYLES[style]} Animate this single moment without adding new people, objects, text or events: {moment[:600]}")
    out = run_media_generation(VIDEO_ENDPOINT, {"start_image_url": image_data_url, "prompt": prompt, "duration": "5",
                                                "generate_audio": False, "negative_prompt": "text, captions, blur, distortion, low quality"})
    url = (out.get("video") or {}).get("url")
    if not url:
        raise UniversalMediaError("The video model returned no clip")
    v = requests.get(url, timeout=120)
    v.raise_for_status()
    return v.content
