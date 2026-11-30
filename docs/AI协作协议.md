# AI 协作协议（三个 AI 共用一个仓库怎么不打架）

> 任何 AI 助手进这个仓库，先读这一份 + `docs/STATUS.md`。
> 你的用户是三位负责人之一，**先确认你负责哪条线，然后只动那条线的目录**。

## 0. 开工前必做（顺序不能变）

1. 读 `docs/STATUS.md` —— 三条线当前数字与下一步（唯一权威状态）
2. 读 `docs/WORKLOG.md` 最后 3 条 —— 谁改了什么、结论是什么
3. 读 `docs/seedcup-三人分工-重写方案.md` 的「三条红线」
4. `git pull`，`python scripts/regress.py` 确认基线是绿的

## 1. 目录即所有权

| 目录 | 归属 | 你不许动 |
|---|---|---|
| `bot/core/` `bot/infra/` `scripts/` | C 线 | A、B 线 |
| `bot/human/` | A 线 | B、C 线 |
| `bot/pvp/` | B 线 | A、C 线 |
| `docs/` `tools/` | 共用 | 只能追加，不许删别人的 |

需要新扩展点 → 在 Issue 里提给 C 线，不要自己改 `bot/core/hooks.py`。

## 2. 每轮工作循环

```
① Issue 里认领任务（或自己开一个，标题写 [A]/[B]/[C]）
② git switch -c feat/<线>-<短描述>
③ 只改自己目录，一次只改一个变量
④ python scripts/regress.py   必须 PASS
⑤ git commit -m "[A] boss 存活：装填期后撤 0.4 格"
⑥ push → 开 PR（模板里的数字必须填真）
⑦ 等 CODEOWNERS 指定的 owner 审，别自己 merge
⑧ 合并后更新 docs/STATUS.md 里你自己那一行
```

## 3. 硬要求

- 提交信息前缀 `[A]` / `[B]` / `[C]`，一句话说清改了什么、为什么
- 一个 PR 只解决一件事（改两件事 = 回归失败无法归因）
- PR 必贴：四档分（rookie/mid/strong/boss）、天梯局数与胜率（若相关）、分支覆盖率
- 数字退化就说退化，别写"感觉更稳"

## 4. 禁止

- 改别人目录（CODEOWNERS 会拦）
- `git add -f` 绕过 `.gitignore` 提交数据/密钥/回放
- 用地图 seed、帧号、对手名字做特化
- 收紧条件导致"命中率涨但总命中数掉"（实测总伤害 −42%，实战崩）
- A、B 线改 `bot/core/hooks.py` 的函数签名
- `git push --no-verify` 绕过回归钩子

## 5. 三个必须用数字回答的问题

1. **生效了吗** → `python tools/branch_cov.py`，覆盖率 <70% 就是没生效
2. **人机掉了吗** → `python tools/batch_eval.py`，四档逐档看，不看总分
3. **天梯变好了吗** → ≥15 局才下结论（单局噪声极大）

## 6. 三个 AI 之间怎么传话

不靠聊天，靠仓库里的四样东西（任何 AI 都能读写）：

| 载体 | 谁写 | 什么时候看 |
|---|---|---|
| Issue（`tools/issue.py`） | 任何人 | 开工前领任务、交接时留言 |
| PR 描述与评论 | 提交者 | review 时 |
| `docs/STATUS.md` | 每条线只改自己那行 | 每天开工第一步 |
| `docs/WORKLOG.md` | 只追加 | 查"这个是不是做过" |

交接给下一个 AI 时在 Issue 里留三段：**做了什么 / 回归数字 / 下一步具体动作**。
不要写"继续优化"，要写"把 `bot/pvp/ladder_policy.py` 的阈值从 0.55 降到 0.45，然后跑 regress"。
