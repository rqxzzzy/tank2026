"""行为克隆：训练"是否开火"和"前进/后退"两个判别器，并反推专家偏好的交战距离。

用法: python rl/bc_train.py
输出: rl/bc_model.json （mu/sd/w_fire/w_fwd/w_back） + 控制台报告
"""
import json

import numpy as np

FEATS = ["dist", "my_reload", "en_reload", "my_spd", "en_spd", "my_perp", "en_perp",
         "my_aim_err", "en_aim_err", "my_hp", "en_hp", "near_wall"]


def auc(y, s):
    order = np.argsort(s)
    y = y[order]
    n1, n0 = y.sum(), len(y) - y.sum()
    if n1 == 0 or n0 == 0:
        return 0.5
    ranks = np.arange(1, len(y) + 1)
    return (ranks[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def fit_logit(X, y, l2=1e-3, iters=800, lr=0.5, balance=False):
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = np.hstack([(X - mu) / sd, np.ones((len(X), 1))])
    w = np.zeros(Z.shape[1])
    sw = None
    if balance:
        pos = max(1.0, y.sum())
        sw = np.where(y > 0.5, len(y) / (2.0 * pos), len(y) / (2.0 * (len(y) - pos)))
    for _ in range(iters):
        p = 1 / (1 + np.exp(-np.clip(Z @ w, -30, 30)))
        err = (p - y) * (sw if balance else 1.0)
        g = Z.T @ err / len(y) + l2 * w
        w -= lr * g
    return mu, sd, w, 1 / (1 + np.exp(-np.clip(Z @ w, -30, 30)))


def main():
    d = np.load(r"D:\seedcup\rl\bc_data.npz")
    X, fire, fwd = d["X"], d["fire"].astype(float), d["fwd"]
    rng = np.random.default_rng(0)
    idx = rng.permutation(len(X))
    cut = int(len(X) * 0.8)
    tr, te = idx[:cut], idx[cut:]

    mu, sd, wf, p = fit_logit(X[tr], fire[tr])
    Zt = np.hstack([(X[te] - mu) / sd, np.ones((len(te), 1))])
    p_te = 1 / (1 + np.exp(-np.clip(Zt @ wf, -30, 30)))
    print("开火判别器 AUC：训练 %.3f 测试 %.3f（正例 %.1f%%）" % (
        auc(fire[tr], p), auc(fire[te], p_te), 100.0 * fire.mean()))

    mub, sdb, wfb, pb = fit_logit(X[tr], fire[tr], balance=True)
    print("开火判别器（类别平衡）平均 P=%.3f，P>0.5 的帧占 %.1f%%" % (
        pb.mean(), 100.0 * (pb > 0.5).mean()))

    mu2, sd2, wfw, _ = fit_logit(X[tr], (fwd[tr] > 0).astype(float))
    mu3, sd3, wbk, _ = fit_logit(X[tr], (fwd[tr] < 0).astype(float))
    Zt2 = np.hstack([(X[te] - mu2) / sd2, np.ones((len(te), 1))])
    Zt3 = np.hstack([(X[te] - mu3) / sd3, np.ones((len(te), 1))])
    print("前进判别器 AUC：%.3f" % auc((fwd[te] > 0).astype(float), 1 / (1 + np.exp(-np.clip(Zt2 @ wfw, -30, 30)))))
    print("后退判别器 AUC：%.3f" % auc((fwd[te] < 0).astype(float), 1 / (1 + np.exp(-np.clip(Zt3 @ wbk, -30, 30)))))

    # 反推专家偏好距离：在每个 (我装填, 敌装填) 格子里，P(前进)=P(后退) 的距离
    print()
    print("专家偏好距离（P(前进) 与 P(后退) 的交点）：")
    bins_r = [(0, 0.15), (0.15, 0.8), (0.8, 1.6)]
    bins_e = [(0, 0.15), (0.15, 0.8), (0.8, 1.6)]
    table = {}
    for rlo, rhi in bins_r:
        for elo, ehi in bins_e:
            m = (X[:, 1] >= rlo) & (X[:, 1] < rhi) & (X[:, 2] >= elo) & (X[:, 2] < ehi)
            if m.sum() < 2000:
                continue
            sub = X[m]
            grid = np.arange(1.0, 8.0, 0.25)
            diff = []
            for gv in grid:
                probe = sub.copy()
                probe[:, 0] = gv
                Zp2 = np.hstack([(probe - mu2) / sd2, np.ones((len(probe), 1))])
                Zp3 = np.hstack([(probe - mu3) / sd3, np.ones((len(probe), 1))])
                pf = (1 / (1 + np.exp(-np.clip(Zp2 @ wfw, -30, 30)))).mean()
                pb = (1 / (1 + np.exp(-np.clip(Zp3 @ wbk, -30, 30)))).mean()
                diff.append(pf - pb)
            diff = np.array(diff)
            sign = np.where(np.diff(np.sign(diff)) != 0)[0]
            star = grid[sign[0]] if len(sign) else float(grid[np.argmin(np.abs(diff))])
            table["%.2f-%.2f|%.2f-%.2f" % (rlo, rhi, elo, ehi)] = round(float(star), 2)
            print("  我装填 %.2f-%.2f  敌装填 %.2f-%.2f  →  目标 %.2f 格（%d 帧）" % (
                rlo, rhi, elo, ehi, star, m.sum()))

    json.dump(dict(feats=FEATS, mu=mu.tolist(), sd=sd.tolist(), w_fire=wf.tolist(),
                   mu_fwd=mu2.tolist(), sd_fwd=sd2.tolist(), w_fwd=wfw.tolist(),
                   mu_back=mu3.tolist(), sd_back=sd3.tolist(), w_back=wbk.tolist(),
                   mu_fire_bal=mub.tolist(), sd_fire_bal=sdb.tolist(),
                   w_fire_bal=wfb.tolist(), pref_dist=table),
              open(r"D:\seedcup\rl\bc_model.json", "w"), indent=1)
    print("\n已写 rl/bc_model.json")


main()
