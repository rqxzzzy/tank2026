"""描述性统计：专家在四种装填局面下各自保持什么距离、什么时候开火。

局面 = (我方装填状态: 已装好/在装填) x (敌方: 已装好/在装填)
输出各局面的：样本数、距离均值、距离分布、开火率、命中率相关的开火距离。

用法: python rl/bc_desc.py
"""
import glob
import json
import math
from collections import defaultdict

import numpy as np

REPLAYS = (glob.glob(r"D:\seedcup\replays_ladder\*.json") +
           glob.glob(r"D:\seedcup\replays_today\*.json"))
BANDS = [(0, 2), (2, 3), (3, 4.5), (4.5, 6), (6, 99)]


def main():
    cell = defaultdict(lambda: {"n": 0, "dist": [], "fire": 0, "fdist": [], "hit": 0})
    for p in REPLAYS:
        try:
            d = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        m = d.get("match") or {}
        nm = str((m.get("red") or {}).get("name")) + str((m.get("blue") or {}).get("name"))
        if "人机" in nm:
            continue
        fr = d["frames"]
        for si in (1, 2):
            ti = 3 - si
            own = 0 if si == 1 else 1
            for i in range(1, min(len(fr), 900)):
                f, pf = fr[i], fr[i - 1]
                a, e = f[si], f[ti]
                pa, pe = pf[si], pf[ti]
                if min(len(a), len(e), len(pa), len(pe)) < 6:
                    continue
                if a[3] <= 0 or e[3] <= 0:
                    continue
                dist = math.hypot(a[0] - e[0], a[1] - e[1])
                key = ("我装好" if pa[5] <= 0.1 else "我在装") + "×" + \
                      ("敌装好" if pe[5] <= 0.1 else "敌在装")
                c = cell[key]
                c["n"] += 1
                c["dist"].append(dist)
                if a[5] > pa[5] + 5:
                    c["fire"] += 1
                    c["fdist"].append(dist)
                    for j in range(i + 1, min(i + 4, len(fr))):
                        if len(fr[j][ti]) > 3 and e[3] - fr[j][ti][3] >= 5:
                            c["hit"] += 1
                            break
    print("%-18s %7s %7s %7s %8s %8s" % ("局面", "样本", "距离均值", "开火率", "开火距", "命中率"))
    for k in ("我装好×敌在装", "我装好×敌装好", "我在装×敌在装", "我在装×敌装好"):
        if k not in cell:
            continue
        c = cell[k]
        n = c["n"]
        fire = c["fire"]
        print("%-18s %7d %7.2f %6.1f%% %8.2f %7.0f%%" % (
            k, n, np.mean(c["dist"]), 100.0 * fire / n,
            np.mean(c["fdist"]) if c["fdist"] else 0.0,
            100.0 * c["hit"] / max(1, fire)))
    print()
    print("各局面的距离分布：")
    for k in ("我装好×敌在装", "我装好×敌装好", "我在装×敌在装", "我在装×敌装好"):
        if k not in cell:
            continue
        dd = np.array(cell[k]["dist"])
        line = "  %-18s" % k
        for b in BANDS:
            frac = ((dd >= b[0]) & (dd < b[1])).mean()
            line += "  %.1f-%.1f:%.0f%%" % (b[0], min(b[1], 99), 100 * frac)
        print(line)


main()
