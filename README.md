# tank2026 协作空间

三人共用的坦克对战工程。旧的单文件版本在 `D:\seedcup`（只读存档，不再改）。

## 开工前先读（任何 AI 助手一样适用）

0. **D:	ank2026\docs\队友上手手册.md —— 第一次接入手把手（给真人看的）**
1. docs/AI协作协议.md —— 目录归属、工作循环、禁止事项
2. docs/STATUS.md —— 三条线的当前数字与下一步
3. docs/seedcup-三人分工-重写方案.md —— 架构与红线

任务用 Issue 管理，命令行入口：python tools/issue.py list

## 谁改哪里（硬规则）

| 目录 | 归属 | 内容 |
|---|---|---|
| `bot/core/` `bot/infra/` `scripts/` | **C 线（基建）** | 地图/运动/几何、扩展点、回放解析、回归、部署 |
| `bot/human/` | **A 线（人机）** | 四档人机策略 |
| `bot/pvp/` | **B 线（天梯）** | 真人局策略、对手建模 |
| `docs/` `tools/` | 共用（只追加） | 文档、诊断脚本 |

A、B 不得修改 `bot/core/`；需要新扩展点时报给 C 线，由 C 线改 `bot/core/hooks.py`。

## 分支

```
main                 受保护，只接受 PR；每次合并前必须 regress 全绿
feat/human-xxx       A 线
feat/pvp-xxx         B 线
feat/core-xxx        C 线
```

提交信息格式：`[A] boss 存活：装填期后撤 0.4 格` / `[B] 开火容差 0.2 格` / `[C] regress 加入覆盖率检查`

## 日常流程

```bash
git pull                    # 每天开工第一步
git switch -c feat/human-1  # 从 main 拉新分支
# ... 改代码 ...
python scripts/regress.py   # 三件套，必须全绿
git commit -am "[A] ..."
git push -u origin feat/human-1
# 在 GitHub 上开 PR，C 线 review 后合并
```

## 数据与账号

- 回放与数据集**不进 git**（`replays_ladder/` 32MB、`datasets/` 46MB），见 `docs/DATASET.md`
- `.env` 不进 git，各人自己放；账号同一套，密码私聊要
- 大文件共享推荐 Syncthing（点对点）或网盘定版 zip

## 三条红线（旧项目用一整天换来的）

1. 分支没触发 = 改动没发生 → 上传前跑 `python tools/branch_cov.py`
2. 收紧条件会砍总伤害 → 命中率涨了但总命中数掉了，一律否决
3. 两个战场最优距离相反 → 人机 boss 2~3 格最危险，真人 2~3 格是唯一有效带
