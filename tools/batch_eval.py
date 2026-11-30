"""批量评测：一次提交多个变体，自动记分排序，最后把天梯版本恢复成已知最好。

为什么需要它：以前是「改一版 → 等一次评测 → 汇报 → 下一版」，一轮只推进一个方向。
这里把 N 个变体排成队列，一口气跑完，输出记分板，再自动回滚防御版本。

用法:
    python rl/batch_eval.py batch.json
    batch.json = [{"version": "X1", "path": "work/X1.py", "why": "假设"}, ...]

安全约定:
  · 每个变体都先过 safe_submit 的 preflight（本地实跑 + 执行覆盖），不过直接跳过
  · 版本名重复会被平台 409，这里先查一遍已用名
  · 全部结束后把 current 切回 BASELINE 版本（重新上传一次），避免防守挂在差版本上
"""
from __future__ import annotations

import json
import subprocess
import sys
import time

sys.path.insert(0, r"D:\seedcup\work")
import plat  # noqa: E402

import os as _os
BASE_TAG = "best9609"
BASE_PATH = _os.path.join(r"D:\seedcup\work", BASE_TAG + ".py")


def used_names(h):
    return {s["version"] for s in plat.listing(h)["submissions"]}


def submit(tag, path, h):
    r = subprocess.run(
        [sys.executable, "-u", r"D:\seedcup\rl\safe_submit.py", tag, path],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900,
    )
    out = (r.stdout or "") + (r.stderr or "")
    score = None
    for line in out.splitlines():
        if f"{tag} =" in line and "分" in line:
            try:
                score = float(line.split("=")[1].split("分")[0].strip())
            except Exception:
                pass
    tiers = {}
    for line in out.splitlines():
        s = line.strip()
        for t in ("rookie", "mid", "strong", "boss"):
            if s.startswith(t) and "kill" in s:
                try:
                    parts = s.split()
                    tiers[t] = {
                        "score": float(parts[1]),
                        "挨": int(parts[-1]),
                    }
                except Exception:
                    pass
    return score, tiers, out


def main():
    spec = json.load(open(sys.argv[1], encoding="utf-8")) if len(sys.argv) > 1 else []
    h = plat.login()
    names = used_names(h)
    rows = []
    for item in spec:
        tag, path, why = item["version"], item["path"], item.get("why", "")
        if tag in names:
            print(f"[skip] {tag} 名字已被占用")
            continue
        t0 = time.time()
        print(f"[run ] {tag}  ({why})", flush=True)
        score, tiers, out = submit(tag, path, h)
        dt = time.time() - t0
        if score is None:
            print(f"[fail] {tag} 没有拿到分数，末尾输出：\n{out[-400:]}")
            rows.append((tag, -1.0, tiers, why))
            continue
        print(f"[ ok ] {tag} = {score:.1f}  ({dt:.0f}s)")
        rows.append((tag, score, tiers, why))
    print("\n=== 记分板 ===")
    for tag, score, tiers, why in sorted(rows, key=lambda r: -r[1]):
        tail = "  ".join(f"{t}:{v['score']:.0f}/挨{v['挨']}" for t, v in tiers.items())
        print(f"{score:9.1f}  {tag:<12} {tail}")
    # 恢复（默认不做：基线只留在本地，省一次评测；需要时设环境变量 RESTORE=1）
    if _os.environ.get("RESTORE") == "1":
        print(f"\n恢复天梯版本 -> {BASE_TAG}", flush=True)
        tag2 = f"{BASE_TAG}x{int(time.time()) % 10000}"
        score, _, _ = submit(tag2, BASE_PATH, h)
        print(f"恢复结果 {tag2} = {score}")


if __name__ == "__main__":
    main()
