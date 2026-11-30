"""死前 40 帧诊断：我们是不是"装好炮却没开就死了"。

对每局失利的回放，取我方 HP 归零前 40 帧，统计：
  - 装填完成的帧占比（reload<=0.05）
  - 装好但没开火的帧占比
  - 与对手的距离
  - 离最近墙体距离 <0.6 格的帧占比（卡墙）

用法: python rl/death_diag.py
"""
import glob
import json
import math
import os
from collections import defaultdict

import numpy as np

REPLAYS = (glob.glob(r"D:\seedcup\replays_ladder\*.json") +
           glob.glob(r"D:\seedcup\replays_today\*.json"))[-300:]


def analyse(path, acc):
    try:
        d = json.load(open(path, encoding="utf-8"))
    except Exception:
        return
    m = d.get("match") or {}
    red = (m.get("red") or {}).get("name") or ""
    blue = (m.get("blue") or {}).get("name") or ""
    if "人机" in red + blue or "灭建国" not in red + blue:
        return
    us_red = "灭建国" in red
    me_i, en_i = (1, 2) if us_red else (2, 1)
    fr = d["frames"]
    if len(fr) < 60:
        return
    grid = (d.get("map") or {}).get("grid") or ""
    W = (d.get("map") or {}).get("width") or 0
    H = (d.get("map") or {}).get("height") or 0

    def wall(x, y):
        if not grid or not W:
            return False
        gx, gy = int(math.floor(x)), int(math.floor(y))
        if gx < 0 or gy < 0 or gx >= W or gy >= H:
            return True
        return grid[gy * W + gx] not in "0."

    # 找死亡帧
    dead = None
    for i, f in enumerate(fr):
        if len(f[me_i]) > 3 and f[me_i][3] <= 0:
            dead = i
            break
    if dead is None or dead < 45:
        return
    seg = fr[max(0, dead - 40):dead]
    loaded = loaded_idle = near_wall = 0
    dists = []
    prev = None
    for f in seg:
        a, e = f[me_i], f[en_i]
        if len(a) < 6 or len(e) < 6:
            continue
        if float(a[5]) <= 0.05:
            loaded += 1
            if prev is not None and abs(float(a[5]) - float(prev[5])) < 1e-9:
                loaded_idle += 1
        dists.append(math.hypot(a[0] - e[0], a[1] - e[1]))
        if wall(a[0], a[1]):
            near_wall += 1
        prev = a
    n = max(1, len(seg))
    acc["games"] += 1
    acc["loaded"] += loaded / n
    acc["loaded_idle"] += loaded_idle / n
    acc["wall"] += near_wall / n
    acc["dist"] += float(np.mean(dists)) if dists else 0.0


def main():
    acc = defaultdict(float)
    for p in REPLAYS:
        analyse(p, acc)
    n = max(1, int(acc["games"]))
    print("失利局 %d 局（死前 40 帧）" % n)
    print("  装填完成时长占比      %.0f%%" % (100 * acc["loaded"] / n))
    print("  装好且没开火时长占比  %.0f%%" % (100 * acc["loaded_idle"] / n))
    print("  贴墙(<=0.6格) 占比    %.0f%%" % (100 * acc["wall"] / n))
    print("  平均交战距离          %.1f 格" % (acc["dist"] / n))


main()
