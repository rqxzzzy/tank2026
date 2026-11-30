"""从真人回放构建行为克隆数据集（专家 = 真人）。

每个样本 = 某一方在某一帧看到的局面 → 它这一帧的动作
特征（双方对称）：
   距离、我装填、敌装填、我速度、敌速度、我横向、敌横向、
   我的炮口偏差角、敌方炮口偏差角、我 HP、敌 HP、我是否贴墙
标签：
   fire（这一帧是否开炮）、forward（-1/0/1）、turn（-1~1）

输出: rl/bc_data.npz
"""
import glob
import json
import math

import numpy as np

REPLAYS = (glob.glob(r"D:\seedcup\replays_ladder\*.json") +
           glob.glob(r"D:\seedcup\replays_today\*.json"))


def wall_of(d):
    grid = (d.get("map") or {}).get("grid") or ""
    W = (d.get("map") or {}).get("width") or 0
    H = (d.get("map") or {}).get("height") or 0

    def fn(x, y):
        if not grid or not W:
            return 0.0
        gx, gy = int(math.floor(x)), int(math.floor(y))
        if gx < 0 or gy < 0 or gx >= W or gy >= H:
            return 1.0
        return 1.0 if grid[gy * W + gx] not in "0." else 0.0
    return fn


def feats(a, pa, e, pe, dist, wall):
    def perp(v, u):
        return abs(v[0] * -u[1] + v[1] * u[0])
    ux, uy = (e[0] - a[0]) / max(dist, 1e-6), (e[1] - a[1]) / max(dist, 1e-6)
    va = (a[0] - pa[0], a[1] - pa[1])
    vb = (e[0] - pe[0], e[1] - pe[1])
    to_e = (math.degrees(math.atan2(e[1] - a[1], e[0] - a[0])) - a[2] + 180) % 360 - 180
    to_a = (math.degrees(math.atan2(a[1] - e[1], a[0] - e[0])) - e[2] + 180) % 360 - 180
    return [dist, float(pa[5]), float(pe[5]), math.hypot(*va), math.hypot(*vb),
            perp(va, (ux, uy)), perp(vb, (ux, uy)), abs(to_e), abs(to_a),
            a[3] / 100.0, e[3] / 100.0, wall(a[0], a[1])]


def main():
    X, Yf, Yw, Yt = [], [], [], []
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
        if len(fr) < 20:
            continue
        wall = wall_of(d)
        for si in (1, 2):
            own = 0 if si == 1 else 1
            ti = 3 - si
            for i in range(2, len(fr)):
                f, pf, ppf = fr[i], fr[i - 1], fr[i - 2]
                a, e = f[si], f[ti]
                pa, pe = pf[si], pf[ti]
                if min(len(a), len(e), len(pa), len(pe)) < 6:
                    continue
                if a[3] <= 0 or e[3] <= 0:
                    continue
                dist = math.hypot(a[0] - e[0], a[1] - e[1])
                fire = 1 if a[5] > pa[5] + 5 else 0
                turn = (a[2] - pa[2] + 180.0) % 360.0 - 180.0
                vx, vy = a[0] - pa[0], a[1] - pa[1]
                hd = math.radians(a[2])
                fwd = vx * math.cos(hd) + vy * math.sin(hd)
                X.append(feats(a, pa, e, pe, dist, wall))
                Yf.append(fire)
                Yw.append(1.0 if fwd > 0.06 else (-1.0 if fwd < -0.06 else 0.0))
                Yt.append(max(-1.0, min(1.0, turn / 18.0)))
    X = np.array(X, float)
    np.savez_compressed(r"D:\seedcup\rl\bc_data.npz", X=X,
                        fire=np.array(Yf), fwd=np.array(Yw), turn=np.array(Yt))
    print("样本 %d 帧，开火 %d（%.1f%%），前进 %d / 后退 %d / 停 %d" % (
        len(X), sum(Yf), 100.0 * sum(Yf) / len(X),
        int((np.array(Yw) > 0).sum()), int((np.array(Yw) < 0).sum()),
        int((np.array(Yw) == 0).sum())))


main()
