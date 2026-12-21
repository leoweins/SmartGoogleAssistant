#!/usr/bin/env python3
"""Log in to the local Home Assistant with the owner credentials and store
access/refresh tokens in .ha_token and .ha_refresh_token (chmod 600)."""
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = "http://localhost:8123"
CLIENT_ID = f"{BASE}/"


def read_creds():
    txt = (HERE / "CREDENTIALS.txt").read_text(encoding="utf-8")
    user = re.search(r"username:\s*(\S+)", txt).group(1)
    pw = re.search(r"password:\s*(\S+)", txt).group(1)
    return user, pw


def post(path, data, form=False, token=None):
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if form:
        body = urllib.parse.urlencode(data).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    else:
        body = json.dumps(data).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(BASE + path, data=body, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode()
            return r.status, (json.loads(raw) if raw.strip() else None)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:300]


def main():
    user, pw = read_creds()
    code, flow = post("/auth/login_flow", {"client_id": CLIENT_ID, "handler": ["homeassistant", None], "redirect_uri": CLIENT_ID})
    if code != 200:
        print("login flow start failed", code, str(flow)[:200]); return 1
    fid = flow["flow_id"]
    code, res = post(f"/auth/login_flow/{fid}", {"client_id": CLIENT_ID, "username": user, "password": pw})
    if code != 200 or res.get("type") != "create_entry":
        print("login failed", code, str(res)[:200]); return 1
    code, tok = post("/auth/token", {"grant_type": "authorization_code", "code": res["result"], "client_id": CLIENT_ID}, form=True)
    if code != 200:
        print("token failed", code, str(tok)[:200]); return 1
    (HERE / ".ha_token").write_text(tok["access_token"]); (HERE / ".ha_token").chmod(0o600)
    (HERE / ".ha_refresh_token").write_text(tok["refresh_token"]); (HERE / ".ha_refresh_token").chmod(0o600)
    print("tokens saved")
    return 0


if __name__ == "__main__":
    sys.exit(main())
