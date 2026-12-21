#!/usr/bin/env python3
"""Tiny Home Assistant WebSocket client (runs inside the homeassistant container).

Usage:  docker exec -i -e HA_TOKEN=... homeassistant python3 - < commands.json
where commands.json is a JSON list of HA websocket commands (without "id").
Each response is printed as one JSON line: {"_cmd": <index>, "id": .., "success": .., "result"/"error": ..}
Env HA_WS_URL overrides ws URL (default ws://localhost:8123/api/websocket).
"""
import asyncio
import json
import os
import sys

import aiohttp


async def main():
    token = os.environ["HA_TOKEN"]
    url = os.environ.get("HA_WS_URL", "ws://localhost:8123/api/websocket")
    raw = sys.stdin.read()
    commands = json.loads(raw) if raw.strip() else []
    async with aiohttp.ClientSession() as session:
        async with session.ws_connect(url, max_msg_size=0) as ws:
            first = await ws.receive_json()
            if first.get("type") != "auth_required":
                print("unexpected first msg:", first)
                return 1
            await ws.send_json({"type": "auth", "access_token": token})
            auth = await ws.receive_json()
            if auth.get("type") != "auth_ok":
                print("auth failed:", {k: auth.get(k) for k in ("type", "message")})
                return 1
            cid = 0
            for idx, cmd in enumerate(commands):
                cid += 1
                msg = dict(cmd)
                msg["id"] = cid
                await ws.send_json(msg)
                while True:
                    resp = await ws.receive_json()
                    if resp.get("id") == cid and resp.get("type") == "result":
                        out = {"_cmd": idx, "id": cid, "success": resp.get("success")}
                        if resp.get("success"):
                            out["result"] = resp.get("result")
                        else:
                            out["error"] = resp.get("error")
                        print(json.dumps(out, ensure_ascii=False))
                        break
            return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
