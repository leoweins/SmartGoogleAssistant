#!/usr/bin/env python3
"""One-time Home Assistant onboarding for the local HA instance.

Creates the owner user (Hebrew UI), finishes onboarding, and stores the
credentials in ./CREDENTIALS.txt (mode 600) and the access token in
./.ha_token (mode 600).
"""
from __future__ import annotations

import json
import secrets
import string
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = "http://localhost:8123"
CLIENT_ID = f"{BASE}/"
CREDS = HERE / "CREDENTIALS.txt"
TOKEN = HERE / ".ha_token"
USERNAME = "leoweins"


def api(path: str, data=None, token: str | None = None, form: bool = False, method: str | None = None):
    url = BASE + path
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = None
    if data is not None:
        if form:
            body = urllib.parse.urlencode(data).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            body = json.dumps(data).encode()
            headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers, method=method or ("POST" if body is not None else "GET"))
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode("utf-8", "ignore")
            try:
                return r.status, (json.loads(raw) if raw.strip() else None)
            except json.JSONDecodeError:
                return r.status, raw[:200]
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "ignore")
        return e.code, raw[:500]


def wait_ready(timeout: int = 120):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            code, _ = api("/api/onboarding")
            if code == 200:
                return
        except Exception:
            pass
        time.sleep(2)
    raise SystemExit("HA did not become ready in time")


def make_password(n: int = 20) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(n))


def main():
    wait_ready()
    code, steps = api("/api/onboarding")
    print("onboarding steps:", steps)

    access_token = None
    if TOKEN.exists():
        cand = TOKEN.read_text().strip()
        code, _ = api("/api/", token=cand)
        if code == 200:
            access_token = cand
            print("using existing token")

    user_done = any(s.get("step") == "user" and s.get("done") for s in (steps or []))
    if access_token is None and not user_done:
        password = make_password()
        code, resp = api(
            "/api/onboarding/users",
            {"client_id": CLIENT_ID, "name": "Leoweins", "username": USERNAME, "password": password, "language": "he"},
        )
        print("create user:", code)
        if code != 200:
            print(resp)
            return 1
        auth_code = resp["auth_code"] if isinstance(resp, dict) else None
        code, tok = api(
            "/auth/token",
            {"grant_type": "authorization_code", "code": auth_code, "client_id": CLIENT_ID},
            form=True,
        )
        print("token:", code)
        if code != 200:
            print(tok)
            return 1
        access_token = tok["access_token"]
        TOKEN.write_text(access_token, encoding="utf-8")
        TOKEN.chmod(0o600)
        CREDS.write_text(
            f"Home Assistant\nURL: {BASE}\nURI (LAN): http://192.168.31.144:8123\nusername: {USERNAME}\npassword: {password}\n",
            encoding="utf-8",
        )
        CREDS.chmod(0o600)
    elif access_token is None:
        print("user step already done; cannot retrieve token without credentials")
        return 1

    done = {s.get("step") for s in (steps or []) if s.get("done")}
    for step, payload in (
        ("core_config", {}),
        ("analytics", {}),
        ("integration", {"client_id": CLIENT_ID, "redirect_uri": CLIENT_ID}),
    ):
        if step in done:
            print(f"step {step}: already done")
            continue
        code, resp = api(f"/api/onboarding/{step}", payload, token=access_token)
        print(f"step {step}: HTTP {code}", (str(resp)[:200] if code not in (200, 403) else ""))

    # Israel time zone + Hebrew UI for the owner (core config update endpoint).
    code, resp = api(
        "/api/config/core/update",
        {"time_zone": "Asia/Jerusalem", "country": "IL", "language": "he", "location_name": "Home"},
        token=access_token,
    )
    print("core/update:", code, str(resp)[:200] if code not in (200, 403) else "")

    code, steps = api("/api/onboarding")
    print("onboarding after:", steps)
    code, me = api("/api/config", token=access_token)
    if code == 200 and isinstance(me, dict):
        print("config:", {k: me.get(k) for k in ("location_name", "language", "country", "time_zone", "version")})
    return 0


if __name__ == "__main__":
    sys.exit(main())
