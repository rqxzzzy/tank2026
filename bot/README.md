# 各线在自己的文件里实现 hooks

A 线：bot/human/policy.py      实现 choose_engage_distance / should_shoot / choose_move
B 线：bot/pvp/ladder_policy.py 同上，但只在 ctx["is_ladder"] 为真时接管
C 线：bot/core/runner.py       按顺序调用，构造 ctx
