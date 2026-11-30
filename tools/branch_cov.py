"""上线前 preflight：算天梯分支在真人局里的实际触发覆盖率。

今天的教训（WORKLOG §92）：闸门把 `_tier_p`（胜出类概率）当成"判成天梯的概率"，
设成 >=0.80，导致一半真人局天梯分支从未开启，所有天梯改动都白做。
这个工具在上线前跑一遍，直接告诉你不同阈值下的开启率。

用法:
    python rl/branch_cov.py work/SWS28055.py
    python rl/branch_cov.py work/SWS28055.py --human   # 只看真人
"""
import glob
import importlib.util
import json
import os
import statistics
import sys


def load_bot(path):
    spec = importlib.util.spec_from_file_location("covbot", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def one_game(mod, frames, me_i, en_i, upto=300):
    b = mod.MyBot()
    b._tier_init()
    for f in frames[:upto]:
        a, e = f[me_i], f[en_i]
        if len(a) < 6 or len(e) < 6:
            continue
        b._tier_acc({"self": {"x": a[0], "y": a[1], "heading": a[2], "hp": a[3],
                              "reload": a[5] / 10.0, "alive": 1},
                     "enemy": {"x": e[0], "y": e[1], "heading": e[2], "hp": e[3],
                               "reload": e[5] / 10.0, "alive": 1}})
    if not getattr(b, "_tier_done", False):
        return None, None
    return (b._tier is None), float(b._tier_p)


def scan(mod, paths, label, limit=120):
    ps = []
    for p in paths[:limit]:
        try:
            d = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        m = d.get("match") or {}
        red = (m.get("red") or {}).get("name", "")
        fr = d.get("frames") or []
        if len(fr) < 80:
            continue
        me_i = 1 if "灭建国" in red else 2
        is_ladder, pv = one_game(mod, fr, me_i, 3 - me_i)
        if is_ladder is None:
            continue
        ps.append(pv if is_ladder else 0.0)
    if not ps:
        print("%s: 无样本" % label)
        return
    print("%-4s 局数 %3d | 判成天梯 %.0f%% | p 中位 %.3f | 开启率 阈0.55=%.0f%% 阈0.65=%.0f%% 阈0.80=%.0f%%" % (
        label, len(ps), 100.0 * sum(1 for x in ps if x > 0) / len(ps),
        statistics.median(ps),
        100.0 * sum(1 for x in ps if x >= 0.55) / len(ps),
        100.0 * sum(1 for x in ps if x >= 0.65) / len(ps),
        100.0 * sum(1 for x in ps if x >= 0.80) / len(ps)))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    mod = load_bot(sys.argv[1])
    scan(mod, sorted(glob.glob(r"D:\seedcup\replays_ladder\*.json")), "真人")
    if "--human" not in sys.argv:
        scan(mod, sorted(glob.glob(r"D:\seedcup\datasets\**\*.json", recursive=True)), "人机")


main()
