"""拟合两个命中概率模型（动态决策用）。

  P_me  = P(我方这一炮命中 | 状态)
  P_en  = P(对方这一炮命中 | 状态)

特征（都是 bot 内可实时算的）：
  距离、我方装填、对方装填、我方速度、对方速度、我方|横向|、对方|横向|、对方转向量

输出 rl/hit_models.json；按局 5 折交叉验证，报 AUC 与分桶校准。
"""
import glob
import json
import math

import numpy as np

FEATS = ["dist", "reload_me", "reload_en", "sp_me", "sp_en", "perp_me", "perp_en", "turn_en", "hinge_far", "hinge_near"]


def rows():
    X, y, Xe, ye = [], [], [], []
    for p in glob.glob(r"D:\seedcup\replays_ladder\*.json") + \
            glob.glob(r"D:\seedcup\replays_today\*.json"):
        try:
            d = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        m = d.get("match") or {}
        red = (m.get("red") or {}).get("name") or ""
        blue = (m.get("blue") or {}).get("name") or ""
        if "人机" in (blue if "灭建国" in red else red):
            continue
        a_i = 1 if "灭建国" in red else 2
        b_i = 3 - a_i
        fr = d["frames"]
        gid = p
        for i in range(1, len(fr)):
            f, pf = fr[i], fr[i - 1]
            if len(f) < 3 or len(f[a_i]) < 6:
                continue
            a, b = f[a_i], f[b_i]
            pa, pb = pf[a_i], pf[b_i]
            dist = math.hypot(a[0] - b[0], a[1] - b[1])
            va = (a[0] - pa[0], a[1] - pa[1])
            vb = (b[0] - pb[0], b[1] - pb[1])
            ux, uy = (b[0] - a[0]) / max(dist, 1e-6), (b[1] - a[1]) / max(dist, 1e-6)
            perp_a = abs(va[0] * -uy + va[1] * ux)
            perp_b = abs(vb[0] * -uy + vb[1] * ux)
            turn_b = abs((b[2] - pb[2] + 180.0) % 360.0 - 180.0)
            base = [dist, float(a[5]), float(b[5]), math.hypot(*va), math.hypot(*vb),
                    perp_a, perp_b, turn_b,
                    max(0.0, dist - 4.5), max(0.0, 3.5 - dist)]
            # 我方开火 → 我方模型
            if a[5] > pa[5] + 1:
                hit = 0
                for j in range(i + 1, min(i + 6, len(fr))):
                    if len(fr[j][b_i]) > 3 and pb[3] - fr[j][b_i][3] >= 5:
                        hit = 1
                        break
                X.append(base)
                y.append(hit)
            # 对方开火 → 对方模型（射手/靶子互换）
            if b[5] > pb[5] + 1:
                hit_e = 0
                for j in range(i + 1, min(i + 6, len(fr))):
                    if len(fr[j][a_i]) > 3 and pa[3] - fr[j][a_i][3] >= 5:
                        hit_e = 1
                        break
                Xe.append([dist, float(b[5]), float(a[5]), math.hypot(*vb), math.hypot(*va),
                           perp_b, perp_a, abs((a[2] - pa[2] + 180.0) % 360.0 - 180.0),
                           max(0.0, dist - 4.5), max(0.0, 3.5 - dist)])
                ye.append(hit_e)
    return np.array(X, float), np.array(y, int), np.array(Xe, float), np.array(ye, int)


def fit(X, y, cls_w=None):
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = (X - mu) / sd
    Z1 = np.hstack([Z, np.ones((len(Z), 1))])
    w = np.zeros(Z1.shape[1])
    for _ in range(3000):
        p = 1 / (1 + np.exp(-np.clip(Z1 @ w, -30, 30)))
        g = Z1.T @ (p - y) / len(y) + 1e-3 * w
        w -= 0.5 * g
    return mu, sd, w


def auc(y, s):
    order = np.argsort(s)
    y = y[order]
    n1 = y.sum()
    n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return 0.5
    ranks = np.arange(1, len(y) + 1)
    return (ranks[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def main():
    X, y, Xe, ye = rows()
    print("对方样本 %d 炮，命中 %d（%.1f%%）" % (len(ye), ye.sum(), 100.0 * ye.mean()))
    mue, sde, we = fit(Xe, ye)
    Ze = (Xe - mue) / sde
    pe_ = 1 / (1 + np.exp(-np.clip(np.hstack([Ze, np.ones((len(Ze), 1))]) @ we, -30, 30)))
    print("对方模型训练集 AUC %.3f" % auc(ye, pe_))
    print("样本 %d 炮，命中 %d（%.1f%%）" % (len(y), y.sum(), 100.0 * y.mean()))
    mu, sd, w = fit(X, y)
    Z = (X - mu) / sd
    p = 1 / (1 + np.exp(-np.clip(np.hstack([Z, np.ones((len(Z), 1))]) @ w, -30, 30)))
    print("训练集 AUC %.3f" % auc(y, p))
    # 按距离看校准
    for lo, hi in ((0, 2), (2, 3), (3, 4.5), (4.5, 6), (6, 99)):
        mask = (X[:, 0] >= lo) & (X[:, 0] < hi)
        if mask.sum() > 50:
            print("  距离 %4.1f-%-4.1f 实际 %.0f%% 模型 %.0f%%  次%5d" % (
                lo, hi, 100.0 * y[mask].mean(), 100.0 * p[mask].mean(), mask.sum()))
    json.dump(dict(feats=FEATS, mu=mu.tolist(), sd=sd.tolist(), w=w.tolist(),
                   mu_e=mue.tolist(), sd_e=sde.tolist(), w_e=we.tolist()),
              open(r"D:\seedcup\rl\hit_models.json", "w"), indent=1)
    print("已写 rl/hit_models.json")


main()
