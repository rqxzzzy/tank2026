"""双轨部署（人机 / 天梯），带硬约束：天梯版的评测分不得低于当前人机分。

平台事实（2026-11-30 实测）：
  - 上传 → 自动评测。human 槽 = 历史最高评测分（best_slots.human）
  - select(sid) → 设 pending_final（天梯出战版本），换版对战结算后变 final
  - rank_strategy.id == final_id → **总榜算的人机分可能取自「天梯出战版本」的评测分**
    （这一点平台没明说，两种解释都成立，所以本工具按最坏情况设闸门）

因此天梯版的规则：先评测 → 分数 >= 当前 human 分才允许 select。
否则总分有两种可能的后果，都不划算。

用法：
  python rl/deploy.py status
  python rl/deploy.py eval   work/XXX.py  --version=EV1            # 只评测，不碰天梯
  python rl/deploy.py ladder work/XXX.py  --version=LAD1           # 评测+闸门+切天梯
  python rl/deploy.py ladder work/XXX.py  --version=LAD1 --force   # 明知会掉分也要切
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time

sys.path.insert(0, r"D:\seedcup\rl")
sys.path.insert(0, r"D:\seedcup\work")

import plat  # noqa: E402
import requests  # noqa: E402
from submit_watch import package  # noqa: E402

ROOT = r"D:\seedcup"
LOG = os.path.join(ROOT, "rl", "deploy_log.jsonl")
PREFLIGHT = os.path.join(ROOT, "rl", "preflight.py")
PASS_MARK = "通过，可以提交"


# ---------- 平台读状态 ----------
def slots():
    h = plat.login()
    d = plat.listing(h)
    subs = {s["id"]: s for s in d["submissions"]}
    s = d.get("best_slots") or {}
    return h, d, subs, s


def score_of(subs, sid):
    s = subs.get(sid) or {}
    ev = s.get("evaluation") or {}
    return ev.get("score")


def ver_of(subs, sid):
    s = subs.get(sid) or {}
    return s.get("version")


def cmd_status():
    h, d, subs, s = slots()
    human, ladder = s.get("human"), s.get("ladder")
    print("人机槽 human  : %-6s %-10s 分=%s" % (human, ver_of(subs, human), score_of(subs, human)))
    print("天梯槽 ladder : %-6s %-10s 分=%s" % (ladder, ver_of(subs, ladder), score_of(subs, ladder)))
    print("天梯出战 final: %-6s %-10s 分=%s" % (d.get("final_id"), ver_of(subs, d.get("final_id")),
                                          score_of(subs, d.get("final_id"))))
    pend = d.get("pending_final_id")
    print("待结算 pending: %-6s %-10s 分=%s" % (pend, ver_of(subs, pend), score_of(subs, pend)))
    print("总分 total=%s   天梯权重下的人机分按 final 计的话，安全线是 >= %s" % (
        s.get("total"), score_of(subs, human)))
    return d


# ---------- 上传（必须过 preflight） ----------
def preflight(src):
    r = subprocess.run([sys.executable, "-u", PREFLIGHT, src], capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    out = (r.stdout or "") + (r.stderr or "")
    if PASS_MARK not in out:
        print("\n".join(out.strip().splitlines()[-15:]))
        raise SystemExit("preflight 未通过，拒绝上传")
    print("preflight OK")


def upload_and_eval(src, version, timeout=420):
    preflight(src)
    h = plat.login()
    zp = package(version, src)
    up = plat.upload(h, zp, version)
    sid = up["submission"]["id"]
    print("[上传] id=%s version=%s" % (sid, version))
    requests.post(plat.BASE + "/api/team/submissions/%d/evaluate" % sid, headers=h, timeout=120)
    print("[评测] 等待中 …")
    deadline = time.time() + timeout
    while time.time() < deadline:
        time.sleep(6)
        d = plat.listing(h)
        for sub in d["submissions"]:
            if sub["id"] != sid:
                continue
            ev = sub.get("evaluation") or {}
            if ev.get("status") == "completed":
                bd = ev.get("breakdown") or {}
                print("[评测] %s = %s  kill=%.0f dmg=%.0f surv=%.0f time=%.0f" % (
                    version, ev.get("score"), bd.get("kill", 0), bd.get("damage", 0),
                    bd.get("survive", 0), bd.get("time", 0)))
                return sid, ev.get("score")
            if ev.get("status") in ("failed", "error"):
                raise SystemExit("评测失败：%s" % ev.get("error"))
    raise SystemExit("评测超时")


def log(role, version, sid, score, src):
    rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "role": role, "version": version,
           "sid": sid, "score": score, "file": os.path.basename(src)}
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


# ---------- 两条轨 ----------
def cmd_eval(src, version):
    sid, score = upload_and_eval(src, version)
    log("eval", version, sid, score, src)
    h, d, subs, s = slots()
    print("[结果] 人机槽=%s (%s)  本次=%s" % (score_of(subs, s.get("human")),
                                          ver_of(subs, s.get("human")), score))


def cmd_ladder(src, version, force=False):
    h0, d0, subs0, s0 = slots()
    base = score_of(subs0, s0.get("human"))
    print("[闸门] 当前人机分 %s；天梯版评测分必须 >= 它才允许切换" % base)
    sid, score = upload_and_eval(src, version)
    log("ladder-eval", version, sid, score, src)
    if base is not None and score is not None and score < base and not force:
        print("[闸门] 拒绝切换：本次 %s < 人机分 %s。天梯版会拉低总榜人机分。" % (score, base))
        print("       要强制切换加 --force（先确认总榜确实按历史最优计分）。")
        return
    plat.select(h0, sid)
    d = plat.listing(h0)
    print("[天梯] select(%s) 已提交；pending_final=%s final=%s" % (
        sid, d.get("pending_final_id"), d.get("final_id")))
    log("ladder-select", version, sid, score, src)


def main():
    args = sys.argv[1:]
    if not args or args[0] == "status":
        cmd_status()
        return
    role = args[0]
    pos = [a for a in args[1:] if not a.startswith("--")]
    if not pos:
        raise SystemExit("缺少 bot 文件路径")
    src = pos[0]
    version = None
    for i, a in enumerate(args):
        if a.startswith("--version="):
            version = a.split("=", 1)[1]
        elif a == "--version" and i + 1 < len(args):
            version = args[i + 1]
    if not version:
        version = os.path.basename(src).replace(".py", "")[:24]
    if role == "eval":
        cmd_eval(src, version)
    elif role == "ladder":
        cmd_ladder(src, version, force=("--force" in args))
    else:
        raise SystemExit("role 只能是 status / eval / ladder")


if __name__ == "__main__":
    main()
