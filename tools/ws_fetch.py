"""用 WebSocket 抓天梯回放（REST 是 410，只有 ws/replay 能拿）。

用法: python rl/ws_fetch.py 10        # 抓最近 10 局天梯
输出: D:\\seedcup\\replays_today\\<match_id>.json
"""
import asyncio
import csv
import json
import os
import sys
import time

import requests
import websockets

sys.path.insert(0, r"D:\seedcup\work")
import plat  # noqa: E402

WS = "wss://tank.dian.org.cn/ws/replay"
OUT = r"D:\seedcup\replays_today"


def token():
    u, p = plat.creds()
    r = requests.post(plat.BASE + "/api/login", json={"username": u, "password": p}, timeout=30)
    return r.json()["token"]


async def fetch(tok, mid, timeout=60.0):
    frames, meta, want = [], None, 0
    async with websockets.connect(f"{WS}/{mid}", open_timeout=20,
                                  additional_headers={"Authorization": "Bearer " + tok},
                                  max_size=32 * 1024 * 1024) as ws:
        t0 = time.time()
        while time.time() - t0 < timeout:
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=15)
            except asyncio.TimeoutError:
                break
            m = json.loads(raw)
            t = m.get("type")
            if t == "start":
                meta = m.get("data") or {}
                if m.get("first"):
                    frames.append(m["first"])
                want = int(m.get("frame_count") or 0)
            elif t == "frames":
                frames.extend(m.get("frames") or [])
            elif t in ("end", "done", "close"):
                break
            if meta is not None and want and len(frames) >= want:
                break
    if meta is None or not frames:
        return None
    meta["frames"] = frames
    return meta


async def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    os.makedirs(OUT, exist_ok=True)
    tok = token()
    rows = list(csv.DictReader(open(r"D:\seedcup\rl\ladder_log.csv", encoding="utf-8")))
    rows.sort(key=lambda r: -int(r["ended_at"]))
    ok = 0
    for r in rows[:n]:
        mid = int(r["match_id"])
        p = os.path.join(OUT, "%d.json" % mid)
        if os.path.exists(p):
            ok += 1
            continue
        try:
            d = await fetch(tok, mid)
        except Exception as e:
            print("✗ %s %s" % (mid, str(e)[:60]))
            continue
        if not d:
            print("✗ %s 空" % mid)
            continue
        json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False)
        ok += 1
        print("✓ %s  %s  %s:%.0f/%.0f" % (mid, r["opponent"][:16], r["hour"], float(r["my"]), float(r["op"])))
    print("抓到 %d 局 → %s" % (ok, OUT))


asyncio.run(main())
