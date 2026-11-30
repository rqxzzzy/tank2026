"""量双方开炮时是否打提前量。

对每一发炮弹：算它发射瞬间的弹道方向，与
  (a) 指向目标当前位置  的夹角
  (b) 指向目标预测位置（当前位置 + 目标速度 × 飞行帧数）的夹角
谁的误差小，就说明它在用哪种瞄法。

用法: python rl/lead_aim.py
"""
import glob
import json
import math
from collections import defaultdict

import numpy as np

REPLAYS = (glob.glob(r"D:\seedcup\replays_ladder\*.json") +
           glob.glob(r"D:\seedcup\replays_today\*.json"))
SHELL_PER_FRAME = 1.2   # 格/帧（12 格/秒 ÷ 10 tick）


def ang_between(ax, ay, bx, by):
    na, nb = math.hypot(ax, ay), math.hypot(bx, by)
    if na < 1e-9 or nb < 1e-9:
        return None
    c = max(-1.0, min(1.0, (ax * bx + ay * by) / (na * nb)))
    return math.degrees(math.acos(c))


def analyse(path, out):
    try:
        d = json.load(open(path, encoding="utf-8"))
    except Exception:
        return
    m = d.get("match") or {}
    red = (m.get("red") or {}).get("name") or ""
    blue = (m.get("blue") or {}).get("name") or ""
    if "人机" in red + blue:
        return
    fr = d["frames"]
    if len(fr) < 20:
        return
    for shooter_i, who in ((1, "red"), (2, "blue")):
        tgt_i = 3 - shooter_i
        name = red if who == "red" else blue
        own = 0 if who == "red" else 1
        prev = None
        for i in range(1, len(fr)):
            f, pf = fr[i], fr[i - 1]
            s, ps = f[shooter_i], pf[shooter_i]
            t, pt = f[tgt_i], pf[tgt_i]
            if len(s) < 6 or len(t) < 6 or len(ps) < 6 or len(pt) < 6:
                prev = f
                continue
            # 新出现的我方炮弹 = 这一帧开火（按上一帧位置就近配对，飞行中的炮弹不算新的）
            old = [(x[0], x[1]) for x in (pf[3] or []) if len(x) > 4 and x[4] == own]
            for sh in (f[3] or []):
                if len(sh) < 5 or sh[4] != own:
                    continue
                if any(math.hypot(sh[0] - ox, sh[1] - oy) < 1.6 for ox, oy in old):
                    continue
                svx, svy = sh[2], sh[3]
                dist = math.hypot(t[0] - sh[0], t[1] - sh[1])
                T = dist / SHELL_PER_FRAME
                tvx, tvy = t[0] - pt[0], t[1] - pt[1]
                e_cur = ang_between(svx, svy, t[0] - sh[0], t[1] - sh[1])
                e_lead = ang_between(svx, svy,
                                     t[0] + tvx * T - sh[0], t[1] + tvy * T - sh[1])
                if e_cur is None or e_lead is None:
                    continue
                band = next((b for b in ((0, 2), (2, 3), (3, 4.5), (4.5, 6), (6, 99))
                             if b[0] <= dist < b[1]), None)
                if band is None:
                    continue
                out[name][band]["cur"].append(e_cur)
                out[name][band]["lead"].append(e_lead)
                out[name][band]["tv"].append(math.hypot(tvx, tvy))
            prev = f


def main():
    out = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for p in REPLAYS:
        analyse(p, out)
    print("%-22s %-10s %5s %9s %9s %7s" % ("射手", "距离带", "炮弹", "瞄当前位置", "瞄提前量", "目标速度"))
    for name, bands in out.items():
        tot = sum(len(v["cur"]) for v in bands.values())
        if tot < 60:
            continue
        for b in ((0, 2), (2, 3), (3, 4.5), (4.5, 6), (6, 99)):
            if b not in bands or len(bands[b]["cur"]) < 20:
                continue
            v = bands[b]
            print("%-22s %4.1f-%-5.1f %5d %8.2f° %8.2f° %6.3f" % (
                name[:22], b[0], b[1], len(v["cur"]),
                np.mean(v["cur"]), np.mean(v["lead"]), np.mean(v["tv"])))


main()
