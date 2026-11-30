"""本地 A/B：直接统计我方命中率/开火距离（不看胜负，胜负没有区分度）。

用法: python rl/local_hitrate.py
"""
import glob
import gzip
import json
import math
import os
import shutil
import subprocess

PY = r"D:\Miniconda3\envs\comsen\python.exe"
ROOT = r"D:\seedcup"
TMP = os.path.join(ROOT, "rl", "_hr")


def run(name, opp, maps=10, seed=777):
    if os.path.isdir(TMP):
        shutil.rmtree(TMP, ignore_errors=True)
    os.makedirs(TMP, exist_ok=True)
    cmd = [PY, "-m", "seedcup.client.local", r"work\%s.py:MyBot" % name,
           "--opponent", r"work\%s.py:MyBot" % opp, "--maps", str(maps),
           "--seed", str(seed), "--replay-dir", TMP]
    subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=1800)
    shots = hits = 0
    fd = []
    endhp = []
    wins = 0
    for p in glob.glob(os.path.join(TMP, "*.gz")):
        try:
            d = json.load(gzip.open(p, "rt", encoding="utf-8"))
        except Exception:
            continue
        fr = d.get("frames") or []
        if fr:
            la, le = fr[-1][1], fr[-1][2]
            if len(la) > 3 and len(le) > 3:
                endhp.append(la[3])
                wins += 1 if le[3] <= 0 and la[3] > 0 else 0
        pa = pe = None
        for f in fr:
            a, e = f[1], f[2]
            if len(a) < 6 or len(e) < 6:
                pa, pe = a, e
                continue
            if pa is not None:
                if a[5] > pa[5] + 5:
                    shots += 1
                    fd.append(math.hypot(a[0] - e[0], a[1] - e[1]))
                if e[3] < pe[3]:
                    hits += 1
            pa, pe = a, e
    return shots, hits, (sum(fd) / len(fd) if fd else 0.0), (
        sum(endhp) / len(endhp) if endhp else 0.0), wins


def main():
    print("%-14s %-8s %6s %6s %7s %9s %7s %5s" % ("版本", "对手", "开炮", "命中", "命中率", "平均开火距", "结束HP", "胜局"))
    for name in ("SWS5T", "SWS25T", "SWS26T"):
        if not os.path.exists(os.path.join(ROOT, "work", name + ".py")):
            print("  跳过（缺 %s）" % name)
            continue
        for opp in ("PVP2", "SWS12"):
            s, h, fd, hp, w = run(name, opp)
            print("%-14s %-8s %6d %6d %6.0f%% %8.2f 格 %6.0f %5d" % (
                name, opp, s, h, 100.0 * h / max(1, s), fd, hp, w))


main()
