"""统计对手在"炮弹在飞"时的躲避行为，看是否随情况变化（自适应）。

对每个回放帧：找出朝某一方飞去的炮弹，算出剩余飞行帧数 T，
再根据该方的动作（转角/前进/横向速度）判断它是"没反应""转向躲""加速脱离""急退"。

用法: python rl/dodge_policy.py
"""
import glob
import json
import math
from collections import defaultdict

import numpy as np

REPLAYS = (glob.glob(r"D:\seedcup\replays_ladder\*.json") +
           glob.glob(r"D:\seedcup\replays_today\*.json"))

BANDS = [(1, 2), (2, 3), (3, 5), (5, 8), (8, 99)]


def shell_vec(sh):
    return sh[2], sh[3]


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
    if len(fr) < 30:
        return
    # owner 0 = 红, 1 = 蓝
    for idx, who in ((1, "red"), (2, "blue")):
        name = red if who == "red" else blue
        own = 0 if who == "red" else 1
        prev = None
        for f in fr:
            st = f[idx]
            if len(st) < 6:
                prev = st
                continue
            x, y, h, hp, _r, reload_ = st[0], st[1], st[2], st[3], st[4], st[5]
            if prev is not None and len(prev) >= 6:
                turn = (h - prev[2] + 180.0) % 360.0 - 180.0
                vx, vy = x - prev[0], y - prev[1]
                spd = math.hypot(vx, vy)
                fwd = (vx * math.cos(math.radians(h)) + vy * math.sin(math.radians(h)))
            else:
                turn = 0.0
                spd = 0.0
                fwd = 0.0
            # 找朝它飞来的炮弹（对方 owner）
            T = None
            lat = None
            for sh in (f[3] or []):
                if len(sh) < 5 or sh[4] == own:
                    continue
                svx, svy = shell_vec(sh)
                sp = math.hypot(svx, svy)
                if sp < 1e-6:
                    continue
                dx, dy = x - sh[0], y - sh[1]
                dist = math.hypot(dx, dy)
                if dist > 12.0:
                    continue
                # 炮弹是否朝我方飞
                if (svx * dx + svy * dy) / (sp * max(dist, 1e-6)) < 0.85:
                    continue
                t = dist / sp
                if T is None or t < T:
                    T = t
                    # 横向速度：垂直于炮弹来向的分量（越大越像在躲）
                    ux, uy = svx / sp, svy / sp
                    lat = abs(vx * -uy + vy * ux)
            key = "no_shell" if T is None else next(
                (b for b in BANDS if b[0] <= T < b[1]), None)
            if key is None:
                prev = st
                continue
            out[name][key]["turn"].append(abs(turn))
            out[name][key]["lat"].append(lat if lat is not None else 0.0)
            out[name][key]["spd"].append(spd)
            out[name][key]["fwd"].append(1.0 if fwd > 0.05 else (-1.0 if fwd < -0.05 else 0.0))
            prev = st


def main():
    out = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for p in REPLAYS:
        analyse(p, out)
    print("%-22s %-9s %5s %7s %7s %7s" % ("对手", "剩余T(帧)", "样本", "|转角|", "横向速度", "前进比例"))
    rows = []
    for name, bands in out.items():
        tot = sum(len(bands[k]["turn"]) for k in bands)
        if tot < 300:
            continue
        for k in ["no_shell"] + [b for b in BANDS if b in bands]:
            if k not in bands or len(bands[k]["turn"]) < 100:
                continue
            b = bands[k]
            label = "无弹" if k == "no_shell" else "%d-%d" % (k[0], min(k[1], 99))
            print("%-22s %-9s %5d %7.2f %7.3f %7.0f%%" % (
                name[:22], label, len(b["turn"]), np.mean(b["turn"]),
                np.mean(b["lat"]), 100.0 * np.mean([x > 0 for x in b["fwd"]])))
        rows.append((tot, name))
    print()
    print("样本量前 8：")
    for tot, name in sorted(rows, reverse=True)[:8]:
        print("  %-24s %d 帧" % (name[:24], tot))


main()
