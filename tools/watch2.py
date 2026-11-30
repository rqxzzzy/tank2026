"""盯着天梯新对局，逐局记账（版本切换前后对比用）。

用法: python rl/watch2.py [分钟]
输出: 每局一行（时间/对手/我分/敌分/胜负），结束打印该时段胜率
"""
import datetime
import sys
import time

import requests

sys.path.insert(0, r"D:\seedcup\work")
import plat  # noqa: E402


def main():
    mins = float(sys.argv[1]) if len(sys.argv) > 1 else 20.0
    h = plat.login()
    seen = set()
    try:
        d0 = requests.get(plat.BASE + "/api/team/matches", headers=h, timeout=20).json()
        ms0 = d0.get("matches") if isinstance(d0, dict) else d0
        seen = {m.get("id") for m in ms0}
    except Exception:
        pass
    t0 = time.time()
    games = []
    while time.time() - t0 < mins * 60:
        try:
            d = requests.get(plat.BASE + "/api/team/matches", headers=h, timeout=20).json()
            ms = d.get("matches") if isinstance(d, dict) else d
            for m in sorted(ms, key=lambda x: x["started_at"]):
                mid = m.get("id")
                if mid in seen or m.get("red_score") is None:
                    continue
                seen.add(mid)
                red_is_us = "灭建国" in str(m.get("red_name"))
                opp = m.get("blue_name") if red_is_us else m.get("red_name")
                if "人机" in str(opp):
                    continue
                our = m.get("red_score") if red_is_us else m.get("blue_score")
                th = m.get("blue_score") if red_is_us else m.get("red_score")
                t = datetime.datetime.fromtimestamp(m["started_at"]).strftime("%H:%M:%S")
                games.append((t, str(opp), our, th))
                print("%s %-22s 我 %5.1f 敌 %5.1f %s%s" % (
                    t, str(opp)[:22], our, th, "胜" if our > th else "负",
                    "  [墙]" if m.get("reason") == "forfeit" else ""), flush=True)
        except Exception as e:
            print("查询失败 %s" % e, flush=True)
        time.sleep(20)
    if games:
        w = sum(1 for g in games if g[2] > g[3])
        print("--- 共 %d 局，胜 %d (%.0f%%)，我均分 %.1f 敌均分 %.1f" % (
            len(games), w, 100.0 * w / len(games),
            sum(g[2] for g in games) / len(games), sum(g[3] for g in games) / len(games)))


main()
