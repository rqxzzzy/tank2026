"""三条线共用的唯一扩展点。签名冻结，改动只能由 C 线发起。

ctx 是一份只读视图（dict），字段由 core/runner.py 提供：
    me, enemy : dict(x, y, heading, hp, reload, alive)    reload 单位是秒 0~1.5
    dist, bearing, aim_err : float                         bearing 指向敌人的方位角（度）
    can_hit : bool                                         视线是否通畅
    wall_dist : float                                      到最近墙的距离（格）
    frame, tick : int
    is_ladder : bool                                       分类器 + 闸门的结果，B 线直接用它
    shots, hits : int                                      本局累计
    en_shot_frame, en_reload_left : int|None               对方开火帧、装填剩余帧
"""
from typing import Any, Dict

Ctx = Dict[str, Any]


def choose_engage_distance(ctx: Ctx) -> float:
    """希望保持的交战距离（格）。A 线在 human/policy.py 覆盖。"""
    return 4.0


def should_shoot(ctx: Ctx) -> bool:
    """是否开火。core 会再做一次"炮口是否对准"的物理检查。"""
    return False


def choose_move(ctx: Ctx) -> int:
    """-1 后退 / 0 停 / +1 前进。"""
    return 0


def post_process(ctx: Ctx, act: dict) -> dict:
    """最后一道手。只允许微调 turn/fire，禁止把 forward 从 0 改成 ±1（历史上导致贴脸崩盘）。"""
    return act
