"""How the console talks to the CortexHR API: the address, the time limits and friendly error messages, in one place.

The address comes from the environment variable CORTEXHR_API_URL (on Render: render.yaml). The console calls the API
from its own server, never from the person's browser, so the browser only ever talks to the console.
"""
from __future__ import annotations

import logging
import os
import re
import time
import uuid

import httpx

from . import CONSOLE_VERSION

ENV_VAR = "CORTEXHR_API_URL"
DEFAULT_URL = "http://127.0.0.1:8000"                 # a local API (python -m uvicorn api_skeleton.app.main:app)
# The free plan puts the API to sleep after 15 quiet minutes; waking it takes about a minute, so the first answer can
# take that long. Connecting must be quick; reading the answer may take up to 2 minutes.
TIMEOUT = httpx.Timeout(15.0, read=120.0)

log = logging.getLogger("cortexhr.console")

# What a person reads when something goes wrong: what happened and what to do next. Never a traceback.
SLOW = ("The AI service took too long to answer. On the free plan it sleeps after 15 quiet minutes and needs about "
        "a minute to wake up. Please try again in a minute.")
UNREACHABLE = ("The console can't reach the AI service right now. It may be waking up (about a minute on the free "
               "plan) or restarting after an update. Please try again in a minute.")
SIGN_IN = "This needs a sign-in. Choose who you are under \"You are\" at the top of the page."
HR_ONLY = ("Only HR and Admin can see this, because it is about individual people. You are signed in as an employee: "
           "choose \"HR manager\" under \"You are\" at the top of the page.")
TOO_BIG = "That is too much to check in one go (the limit is 2 MB). Please send fewer rows at a time."
BUSY = "The AI service is busy. Please try again in a few seconds."
OUR_SIDE = ("Something went wrong on the AI service's side. Please try again. If it keeps happening, tell the "
            "CortexHR team and quote this reference: {ref}.")


class FriendlyError(Exception):
    """An error a person can read and act on. `kind` is for tests and logs; `reference` matches the API's log line."""

    def __init__(self, message: str, kind: str = "error", reference: str | None = None, problems: list | None = None):
        super().__init__(message)
        self.message, self.kind, self.reference, self.problems = message, kind, reference, problems or []


def api_url(env: dict | None = None) -> str:
    """The API's address from CORTEXHR_API_URL (default: a local API), without a trailing slash."""
    env = os.environ if env is None else env
    url = (env.get(ENV_VAR) or DEFAULT_URL).strip().rstrip("/")
    if not re.match(r"^https?://[^\s/]+(:\d+)?$", url):
        raise ValueError(f"{ENV_VAR} must be an address like https://cortexhr-api.onrender.com, not {url!r}")
    return url


def _body(response: httpx.Response) -> dict:
    try:
        body = response.json()
    except ValueError:
        return {}
    if isinstance(body, dict) and isinstance(body.get("detail"), dict):   # FastAPI's HTTPException wraps it in "detail"
        return body["detail"]
    return body if isinstance(body, dict) else {}


def friendly(response: httpx.Response) -> FriendlyError:
    """Turn an error answer from the API into a message for a person."""
    status, body = response.status_code, _body(response)
    ref = body.get("request_id") or response.headers.get("x-request-id") or "none"
    if status == 401:
        return FriendlyError(SIGN_IN, "not_signed_in", ref)
    if status == 403:
        return FriendlyError(HR_ONLY, "not_allowed", ref)
    if status == 404:
        return FriendlyError(body.get("message") or "Not found.", "not_found", ref)
    if status == 413:
        return FriendlyError(TOO_BIG, "too_large", ref)
    if status == 422:
        problems = body.get("problems") or []
        return FriendlyError(body.get("message") or "Some details are not valid.", "invalid_input", ref, problems)
    if status in (429, 502, 503, 504):
        return FriendlyError(UNREACHABLE if status in (502, 503, 504) else BUSY, "busy", ref)
    return FriendlyError(OUR_SIDE.format(ref=ref), "server_error", ref)


class CortexAPI:
    """A small client for the CortexHR API. Give it an httpx.Client to test it against an app in the same process."""

    def __init__(self, base_url: str | None = None, client: httpx.Client | None = None):
        self.base_url = base_url or (str(client.base_url).rstrip("/") if client is not None else api_url())
        self.client = client or httpx.Client(base_url=self.base_url, timeout=TIMEOUT,
                                             headers={"User-Agent": f"cortexhr-{CONSOLE_VERSION}"})

    def get(self, path: str, params: dict | None = None, user: str | None = None):
        return self._call("GET", path, params=params, user=user)

    def post(self, path: str, body, user: str | None = None, params: dict | None = None):
        return self._call("POST", path, json=body, params=params, user=user)

    def _call(self, method: str, path: str, *, user: str | None = None, **kwargs):
        rid = "con-" + uuid.uuid4().hex[:12]                  # the API keeps this id: its log line and ours match
        headers = {"X-Request-ID": rid} | ({"X-Demo-User": user} if user else {})
        start = time.perf_counter()
        try:
            response = self.client.request(method, path, headers=headers, **kwargs)
        except httpx.TimeoutException:
            log.warning("%s %s timed out rid=%s", method, path, rid)
            raise FriendlyError(SLOW, "timeout", rid) from None
        except httpx.TransportError as e:
            log.warning("%s %s unreachable (%s) rid=%s", method, path, type(e).__name__, rid)
            raise FriendlyError(UNREACHABLE, "unreachable", rid) from None
        log.info("%s %s %s %.0fms rid=%s", method, path, response.status_code, (time.perf_counter() - start) * 1000, rid)
        if response.status_code >= 400:
            raise friendly(response)
        try:
            return response.json()
        except ValueError:
            raise FriendlyError(OUR_SIDE.format(ref=rid), "bad_answer", rid) from None
