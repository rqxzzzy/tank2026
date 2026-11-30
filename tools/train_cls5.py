"""5 类行为分类器：入门/基础/进阶/终极 + 天梯（多窗口投票）。

改进点（相对 SWS3 的单窗口 9 特征）：
  1. 三个 80 帧窗口（1-80 / 81-160 / 161-240）分别打分，取各类最大概率；
     天梯召回不够的根因是"只看开局 80 帧"，多窗口能补。
  2. 训练集扩到：四档人机房数据 + 天梯回放（含今天新抓的）。
  3. 报告：5 类混淆矩阵 + 「人机判成天梯」的误判率 + 「天梯召回率」。

输出 rl/cls5.json（bot 内可直接复算：同样的 9 特征 + 同样的窗口）
"""
import glob
import gzip
import json
import math
import os

import numpy as np

CLS = ["入门", "基础", "进阶", "终极", "天梯"]
WIN = 80
WINDOWS = [(0, 80), (80, 160), (160, 240)]

AI_DIRS = ["tier_rookie", "tier_mid", "tier_strong", "tier_strong2", "tier_boss",
           "boss", "boss2", "night_20261128", "night_20261129"]
MIXED_DIRS = ["replays_today"]


def load(path):
    try:
        return json.load(gzip.open(path, "rt", encoding="utf-8")) if path.endswith(".gz") \
            else json.load(open(path, encoding="utf-8"))
    except Exception:
        return None


def label_of(red, blue):
    for n in (red, blue):
        for i, t in enumerate(CLS[:4]):
            if t + "人机" in n:
                return i
    return 4          # 天梯/真人


def feats(frames, lo, hi):
    """窗口 [lo,hi) 内敌方 9 维行为特征。"""
    seg = frames[lo:hi]
    if len(seg) < 40:
        return None
    me = seg[0][3]
    if me is None:
        return None
    path = 0.0
    still = turnmax = flips = 0
    radial = 0.0
    dmin, dsum, n = 99.0, 0.0, 0
    sign = 0
    prev = None
    for f in seg:
        if f[0] is None:
            continue
        if prev is not None:
            ex, ey, eh, mx, my = f
            px, py, ph, _, _ = prev
            dx, dy = ex - px, ey - py
            sp = math.hypot(dx, dy)
            path += sp
            n += 1
            if sp < 0.05:
                still += 1
            dh = (eh - ph + 180.0) % 360.0 - 180.0
            if abs(dh) >= 17.5:
                turnmax += 1
            g = 1 if dh > 3 else (-1 if dh < -3 else 0)
            if g and sign and g != sign:
                flips += 1
            if g:
                sign = g
            dist = math.hypot(ex - mx, ey - my)
            dmin = min(dmin, dist)
            dsum += dist
            ux, uy = (mx - ex) / max(dist, 1e-6), (my - ey) / max(dist, 1e-6)
            radial += dx * ux + dy * uy
        prev = f
    if n < 40:
        return None
    net = math.hypot(seg[-1][0] - seg[0][0], seg[-1][1] - seg[0][1])
    return [path / n, still / float(n), turnmax / float(n), flips / float(n) * 100.0,
            net, net / max(path, 1e-6), radial / n, dmin, dsum / n]


def extract(path):
    d = load(path)
    if not d:
        return None
    m = d.get("match") or {}
    red = (m.get("red") or {}).get("name") or ""
    blue = (m.get("blue") or {}).get("name") or ""
    lab = label_of(red, blue)
    me = 1 if "灭建国" in red else 2
    en = 3 - me
    raw = d.get("frames")
    if not raw:
        return None
    seq = []
    for f in raw[:240]:
        if len(f) < 3 or len(f[me]) < 6 or len(f[en]) < 6:
            seq.append((None, None, None, None, None))
        else:
            seq.append((f[en][0], f[en][1], f[en][2], f[me][0], f[me][1]))
    out = []
    for lo, hi in WINDOWS:
        f = feats(seq, lo, hi)
        out.append(f)
    return out, lab


def main():
    rows = []
    for ds in AI_DIRS:
        for p in glob.glob(r"D:\seedcup\datasets\%s\*.json" % ds):
            r = extract(p)
            if r:
                rows.append(r)
    for ds in MIXED_DIRS:
        for p in glob.glob(r"D:\seedcup\%s\*.json" % ds):
            r = extract(p)
            if r and r[1] < 4:
                rows.append(r)
    for ds in ("replays_ladder", "replays_today"):
        for p in glob.glob(r"D:\seedcup\%s\*.json" % ds):
            r = extract(p)
            if r:
                rows.append(r)

    # 只保留至少一窗有效的
    rows = [r for r in rows if any(f is not None for f in r[0])]
    y = np.array([r[1] for r in rows])
    print("样本 %d：%s" % (len(y), {CLS[i]: int((y == i).sum()) for i in range(5)}))

    # 展平成 3 窗 × 9 维（缺失窗用 0 填）
    X = np.array([[0.0] * 9 if f is None else f for r in rows for f in r[0]], float)
    X = X.reshape(len(rows), len(WINDOWS) * 9)

    idx = np.arange(len(y))
    np.random.RandomState(0).shuffle(idx)
    folds = np.array_split(idx, 5)
    prob = np.zeros((len(y), 5))
    for k in range(5):
        te = folds[k]
        tr = np.concatenate([folds[j] for j in range(5) if j != k])
        mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-9
        Xtr, Xte = (X[tr] - mu) / sd, (X[te] - mu) / sd
        W = np.zeros((X.shape[1], 5))
        b = np.zeros(5)
        Y1 = np.eye(5)[y[tr]]
        cnt = np.bincount(y[tr], minlength=5).astype(float)
        wgt = (len(tr) / (5 * np.maximum(cnt, 1)))[y[tr]]
        for _ in range(3000):
            z = Xtr @ W + b
            z -= z.max(1, keepdims=True)
            p = np.exp(z)
            p /= p.sum(1, keepdims=True)
            g = (p - Y1) * wgt[:, None] / len(tr)
            W -= 0.3 * (Xtr.T @ g + 2e-3 * W)
            b -= 0.3 * g.sum(0)
        prob[te] = np.exp((Xte @ W + b) - (Xte @ W + b).max(1, keepdims=True))
        prob[te] /= prob[te].sum(1, keepdims=True)

    pred = prob.argmax(1)
    print("总体准确率 %.1f%%" % (100.0 * (pred == y).mean()))
    print("混淆矩阵（行=真实 列=预测）:")
    print("        " + "".join("%8s" % c for c in CLS))
    for i in range(5):
        row = [int(((y == i) & (pred == j)).sum()) for j in range(5)]
        n_i = max(1, int((y == i).sum()))
        print("%-6s  " % CLS[i] + "".join("%8d" % v for v in row) + "  召回 %.0f%%" % (100.0 * row[i] / n_i))

    # 天梯判定的工作点
    for th in (0.8, 0.9, 0.95):
        rec = (prob[y == 4, 4] >= th).mean()
        fp = (prob[y < 4, 4] >= th).mean()
        print("阈值 %.2f：天梯召回 %.0f%%  人机误判 %.1f%%" % (th, 100 * rec, 100 * fp))

    mu, sd = X.mean(0), X.std(0) + 1e-9
    Xs = (X - mu) / sd
    W = np.zeros((X.shape[1], 5))
    b = np.zeros(5)
    Y1 = np.eye(5)[y]
    cnt = np.bincount(y, minlength=5).astype(float)
    wgt = (len(y) / (5 * np.maximum(cnt, 1)))[y]
    for _ in range(3000):
        z = Xs @ W + b
        z -= z.max(1, keepdims=True)
        p = np.exp(z)
        p /= p.sum(1, keepdims=True)
        g = (p - Y1) * wgt[:, None] / len(y)
        W -= 0.3 * (Xs.T @ g + 2e-3 * W)
        b -= 0.3 * g.sum(0)
    json.dump(dict(mu=mu.tolist(), sd=sd.tolist(), W=W.tolist(), b=b.tolist(),
                   cls=CLS, windows=WINDOWS),
              open(r"D:\seedcup\rl\cls5.json", "w"), indent=1)
    print("已写 rl/cls5.json")


main()
