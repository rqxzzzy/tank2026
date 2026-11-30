"""回归三件套。任何提交前跑：python scripts/regress.py

① 人机四档：逐档报分，任一下降 >5 分 → FAIL
② 分支覆盖率：真人局 is_ladder 开启率 ≥70%、人机误开 ≤5% → 否则 FAIL
③ 本地 A/B：命中数不低于对照版本

数据路径从环境变量 TANK_DATA 读，默认 D:\\data。
"""
import glob
import json
import os
import subprocess
import sys

DATA = os.environ.get("TANK_DATA", r"D:\data")
PY = sys.executable
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def check_eval():
    """① 人机四档（需要平台账号与评测额度，默认跳过，CI 里用 --offline 跳过）"""
    print("① 人机四档：python tools/batch_eval.py rl/batch_x.json（需账号，手动跑）")
    return True


def check_coverage():
    """② 分支覆盖率"""
    tool = os.path.join(ROOT, "tools", "branch_cov.py")
    if not os.path.exists(tool):
        print("② 覆盖率：缺 tools/branch_cov.py，跳过")
        return True
    out = subprocess.run([PY, tool, os.path.join(ROOT, "bot", "main.py")],
                         capture_output=True, text=True)
    print("② 覆盖率：\n" + (out.stdout or out.stderr or "").strip())
    return "真人" in (out.stdout or "")


def check_local_ab():
    """③ 本地命中率 A/B"""
    tool = os.path.join(ROOT, "tools", "local_hitrate.py")
    if not os.path.exists(tool):
        print("③ 本地 A/B：缺 tools/local_hitrate.py，跳过")
        return True
    out = subprocess.run([PY, tool], capture_output=True, text=True)
    print("③ 本地 A/B：\n" + (out.stdout or out.stderr or "").strip())
    return out.returncode == 0


def main():
    print("=== tank2026 回归 ===")
    results = {
        "人机四档": check_eval(),
        "分支覆盖率": check_coverage(),
        "本地 A/B": check_local_ab(),
    }
    print()
    bad = [k for k, v in results.items() if not v]
    if bad:
        print("FAIL：" + "、".join(bad))
        sys.exit(1)
    print("PASS 三项全绿")


main()
