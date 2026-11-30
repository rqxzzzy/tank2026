"""开炮时目标的横向速度 vs 是否命中（判断是否会"挑时机开火"）。

对每一发炮弹：记录发射瞬间目标相对弹道的横向速度 |v_perp|，以及这发是否命中。
输出：按 |v_perp| 分桶的 开炮数 / 命中率，按射手分开。

用法: python rl/fire_timing.py
"""
import glob
import json
import math
from collections import defaultdict

import numpy as np

REPLAYS = (glob.glob(r"D:\seedcup\replays_ladder\*.json") +
           glob.glob(r"D:\seedcup\replays_today\*.json"))
BINS = [(0.0, 0.05), (0.05, 0.10), (0.10, 0.15), (0.15, 0.20), (0.20, 0.30), (0.30, 9)]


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
        for i in range(1, len(fr)):
            f, pf = fr[i], fr[i - 1]
            s, t, pt = f[shooter_i], f[tgt_i], pf[tgt_i]
            if len(s) < 6 or len(t) < 6 or len(pt) < 6:
                continue
            old = [(x[0], x[1]) for x in (pf[3] or []) if len(x) > 4 and x[4] == own]
            for sh in (f[3] or []):
                if len(sh) < 5 or sh[4] != own:
                    continue
                if any(math.hypot(sh[0] - ox, sh[1] - oy) < 1.6 for ox, oy in old):
                    continue
                svx, svy = sh[2], sh[3]
                sp = math.hypot(svx, svy)
                if sp < 1e-6:
                    continue
                ux, uy = svx / sp, svy / sp
                tvx, tvy = t[0] - pt[0], t[1] - pt[1]
                vperp = abs(tvx * -uy + tvy * ux)
                dist = math.hypot(t[0] - sh[0], t[1] - sh[1])
                hit = 0
                for j in range(i + 1, min(i + 4, len(fr))):
                    if len(fr[j][tgt_i]) > 3 and t[3] - fr[j][tgt_i][3] >= 5:
                        hit = 1
                        break
                b = next((bb for bb in BINS if bb[0] <= vperp < bb[1]), None)
                if b is None:
                    continue
                key = "%s|%.2f-%.2f" % (name, b[0], b[1])
                out[key][0] += 1
                out[key][1] += hit
                out[name + "|ALL"][0] += 1
                out[name + "|ALL"][1] += hit


def main():
    out = defaultdict(lambda: [0, 0])
    for p in REPLAYS:
        analyse(p, out)
    names = sorted({k.split("|")[0] for k in out if "|ALL" in k},
                   key=lambda n: -out[n + "|ALL"][0])[:6]
    print("每格 = 开炮数 / 命中率")
    head = "%-20s" % "射手"
    for b in BINS:
        head += " %11s" % ("%.2f-%.2f" % (b[0], min(b[1], 0.99)))
    head += "  %8s" % "总体"
    print(head)
    for n in names:
        line = "%-20s" % n[:20]
        for b in BINS:
            k = "%s|%.2f-%.2f" % (n, b[0], b[1])
            c, h = out.get(k, [0, 0])
            line += " %11s" % ("%d/%d" % (c, 100 * h // c) + "%" if c else "-")
        c, h = out[n + "|ALL"]
        line += "  %7.0f%%" % (100.0 * h / max(1, c))
        print(line)


main()
