"""开炮时目标转向速度 vs 命中率（看顶级玩家是否回避"目标正在急转"的时刻）。

用法: python rl/fire_turn.py
"""
import glob
import json
import math
from collections import defaultdict

REPLAYS = (glob.glob(r"D:\seedcup\replays_ladder\*.json") +
           glob.glob(r"D:\seedcup\replays_today\*.json"))
BINS = [(0, 2), (2, 6), (6, 12), (12, 19)]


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
        for i in range(2, len(fr)):
            f, pf, ppf = fr[i], fr[i - 1], fr[i - 2]
            s, t, pt, ppt = f[shooter_i], f[tgt_i], pf[tgt_i], ppf[tgt_i]
            if min(len(s), len(t), len(pt), len(ppt)) < 6:
                continue
            turn = abs((t[2] - pt[2] + 180.0) % 360.0 - 180.0)
            old = [(x[0], x[1]) for x in (pf[3] or []) if len(x) > 4 and x[4] == own]
            for sh in (f[3] or []):
                if len(sh) < 5 or sh[4] != own:
                    continue
                if any(math.hypot(sh[0] - ox, sh[1] - oy) < 1.6 for ox, oy in old):
                    continue
                dist = math.hypot(t[0] - sh[0], t[1] - sh[1])
                hit = 0
                for j in range(i + 1, min(i + 4, len(fr))):
                    if len(fr[j][tgt_i]) > 3 and t[3] - fr[j][tgt_i][3] >= 5:
                        hit = 1
                        break
                b = next((bb for bb in BINS if bb[0] <= turn < bb[1]), None)
                if b is None:
                    continue
                k = "%s|%d-%d" % (name, b[0], b[1])
                out[k][0] += 1
                out[k][1] += hit
                out[name + "|ALL"][0] += 1
                out[name + "|ALL"][1] += hit


def main():
    out = defaultdict(lambda: [0, 0])
    for p in REPLAYS:
        analyse(p, out)
    names = sorted({k.split("|")[0] for k in out if "|ALL" in k},
                   key=lambda n: -out[n + "|ALL"][0])[:7]
    print("%-20s %13s %13s %13s %13s %8s" % (
        "射手", "转0-2°/帧", "2-6°", "6-12°", "12-19°", "总体"))
    for n in names:
        line = "%-20s" % n[:20]
        for b in BINS:
            c, h = out.get("%s|%d-%d" % (n, b[0], b[1]), [0, 0])
            line += " %13s" % ("%d/%d%%" % (c, 100 * h // c) if c else "-")
        c, h = out[n + "|ALL"]
        line += " %7.0f%%" % (100.0 * h / max(1, c))
        print(line)


main()
