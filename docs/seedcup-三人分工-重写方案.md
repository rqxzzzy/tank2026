# 坦克对战 · 从零重写的三人分工方案

> 现状：单文件 bot 1360 行，所有行为挤在 `_decide_inner` 里，参数互相耦合。
> 今天一整天证明了三个结构性毛病：① 一处改动影响全部战场 ② 分支是否触发没人验证 ③ 没有回归测试。
> 重写目标不是"再调一版"，而是**把三个人能并行干活**这件事本身做出来。

---

## 二、当前真实数据（重写的靶子）

### 人机（评测，确定性，满分 11600）
```
              现在    满分    缺口
rookie        2669    2900    231
mid           2722    2900    178
strong        2236    2900    664
boss          2009    2900    891
合计          9636   11600   1964
```
构成：kill 2000/2000（满）、damage 2000/2000（满）、survive 3030/4000、time 2606/3600。
⇒ **缺口全在 strong 与 boss 的存活（survive+time）**，共 1964 分。

### 天梯（真人，有噪声）
```
闸门修复前：133 局胜 11（8%），均分 48 : 195
闸门修复后：14 局胜 6（43%），均分 104.6 : 121.2
```
机制事实：真人局有效开火带 2~3 格（命中 48~51%），3 格以上 25%→0；
我们死在 2.8 格空膛期（死前 40 帧炮膛满只占 8%）。

---

## 三、架构：一个冻结的 core + 三条可插拔线

```
bot/
  core/                 ← C 线维护，接口冻结，其他人只读
    world.py            地图、墙体、视线(can_hit)、可达性
    motion.py           运动学（速度 0.25 格/帧、转向 18°/帧）、路径、贴墙修正
    geometry.py         开火几何、命中半径、飞行时间、提前量
    hooks.py            ★ 唯一的扩展点定义（见下）
    runner.py           统一 decide()：按顺序调用三条线的 hook
  human/                ← A 线：打人机
    policy.py           engage_distance / survive / time 三个策略
  pvp/                  ← B 线：打真人
    ladder_policy.py    开火带、走位、节奏
    opp_model.py        对手行为模型（从回放学）
  infra/                ← C 线：数据与回归
    replay.py           回放解析（platform .json 与本地 .json.gz）
    features.py         公共特征（双方速度/装填/横向/夹角）
    regress.py          回归三件套（见第五节）
    laddersub.py        分类器 + 闸门（branch_cov 保护）
```

**硬规则**：A、B 线不得修改 `core/`，只能实现 `hooks.py` 里的函数。
C 线改 core 必须跑全量回归，并且把 core 版本号写进每次提交。

---

## 四、三人分工

### A 线（人机线）—— 目标：9636 → **10500+**
- 主战场：strong / boss 两档的存活（缺 1555 分）
- 负责：`human/policy.py` 的三个 hook（见接口契约）
- 必做实验：
  1. boss 档的"换血 vs 换时间"（1 血 = 10 帧，是零和）
  2. 装填期的位置选择（boss 在 2~3 格命中 79%，3~4.5 格 21.6%）
  3. 四档分别调参，最后合并成一套（A 线内部可以按档位分支，但必须逐档回归）
- 度量：`python rl/batch_eval.py`，四档逐档报分，禁止只看总分
- 禁忌：不要改 `pvp/`；不要把天梯侧的规则写进 core

### B 线（天梯线）—— 目标：真人胜率 8% → **50%+**
- 主战场：法则克兰这类强手（它开火距 2.3~2.5 格、10 炮全中）
- 负责：`pvp/ladder_policy.py` + `pvp/opp_model.py`
- 必做实验：
  1. 开火时机：炮口偏差 15° → 7°（**不能减少总开炮数**，这是已证否的坑）
  2. 装填期：2~3 格死亡带怎么离开（同速逃不掉，只能靠墙断视线或贴进 <2）
  3. 对手建模：从 1013 局回放学"它在什么状态下开火/贴上来"，只用来预测不照抄
- 度量：每晚 25 局天梯，≥15 局才下结论；同时用 `rl/branch_cov.py` 确认分支开启率
- 禁忌：不要动 `human/policy.py`；不要为了让天梯涨而牺牲人机分（评测闸门会拦）

### C 线（基础设施）—— 目标：**任何改动都能在 15 分钟内被证伪**
- 负责 core + infra + 部署
- 必做：
  1. 回放解析统一（platform 与本地两种格式、`.json` 与 `.json.gz`）
  2. `regress.py` 三件套（人机四档 / 分支覆盖率 / 本地命中率 A/B）
  3. 部署闭环：`deploy.py` + `queue_select.py`（409/410 自动处理）+ 额度计数（25 次/天）
  4. 分类器与闸门维护：`branch_cov.py` 必须在 CI 里跑，开启率 <70% 直接拦下
- 交付物：一个命令 `python -m bot.infra.regress` 输出三项通过/失败

---

## 五、接口契约（hooks.py）

```python
# core/hooks.py —— 所有线共用的扩展点，签名冻结

def choose_engage_distance(ctx) -> float:
    """返回希望保持的交战距离（格）。ctx 见下。"""
    return 4.0

def should_shoot(ctx) -> bool:
    """是否开火。ctx 里已含 can_hit / 炮口偏差 / 双方装填。"""
    return False

def choose_move(ctx) -> int:
    """-1 后退 / 0 停 / +1 前进。"""
    return 0

def post_process(ctx, act) -> dict:
    """最后一道手，可改 forward/turn/fire（不要在这里放大动作）。"""
    return act
```

`ctx` 字段（C 线保证稳定）：
```
me/enemy : x, y, heading, hp, reload(秒 0~1.5), alive
dist, bearing, aim_err, can_hit, wall_dist, frame, tick
is_ladder : bool（已含闸门，B 线直接用它判断）
shots, hits, en_shot_frame, en_reload_left
```

**禁止**：
- 在 hook 里访问 `core` 私有状态
- 用 `frame` 或地图 seed 做特化
- 在 `post_process` 里把 forward 从 0 改成 ±1（历史上导致贴脸崩盘）

---

## 六、回归三件套（每次提交必跑，C 线实现）

```
python -m bot.infra.regress
  ① 人机四档：rookie/mid/strong/boss 逐档报分，任一下降 >5 分即 FAIL
  ② 分支覆盖率：rl/branch_cov.py，真人局 ≥70%，人机误开 ≤5%，否则 FAIL
  ③ 本地 A/B：rl/local_hitrate.py，命中数不得低于对照版本
```

线上额度只有 25 次/天（人机）与 25 局/天（天梯），**回归不过不许上传**。

---

## 七、可直接复用的资产（不要重写）

| 资产 | 位置 | 说明 |
|---|---|---|
| 回放数据 | `replays_ladder/`（1013 局真人）、`replays_today/` | 最大的资产，别丢 |
| 回放解析坑 | `rl/ws_fetch.py`、`datasets/README.txt` | REST 是 410，只能走 `wss://.../ws/replay` |
| 分类器 | `rl/train_cls5.py` + `cls5.json`（84.9%，闸门 0.55） | 人机/PVP 分流，直接搬 |
| 命中概率模型 | `rl/fit_hit_models.py`（AUC 0.881 / 0.899） | P_me / P_en，可当 hook 的输入 |
| 行为克隆 | `rl/bc_data.py` + `bc_train.py`（开火 AUC 0.956） | 学"真人什么时候开火" |
| 诊断工具 | `death_diag.py` / `lead_aim.py` / `fire_timing.py` / `dodge_policy.py` | 直接用于定位问题 |
| 部署闭环 | `rl/deploy.py` / `queue_select.py` / `watch2.py` | 含 409/410 处理与闸门 |
| 交接包 | `seedcup-交接-20261130.zip` | 全部历史、坑、数据说明 |

---

## 八、节奏（两周）

| 天 | A 线 | B 线 | C 线 |
|---|---|---|---|
| 1-2 | 读四档回放，定位 strong/boss 失分帧 | 拆法则克兰 5 局，逐帧对照 | 搭 core 骨架 + regress 三件套 |
| 3-5 | boss 存活专项（换血/换时间） | 开火时机专项（15°→7°） | 分类器与闸门固化，接 CI |
| 6-8 | 四档分别最优 + 合并 | 装填期脱困（断视线/贴进） | 回放解析统一 + 对手模型接口 |
| 9-10 | 全档回归、冻结 | 25 局天梯 A/B | 压力测试（误判率、覆盖率） |
| 11-12 | 联调：一套代码两战场切换 | 同左 | 发布流程定稿 |
| 13-14 | 提交最终版 + 文档 | 提交最终版 + 文档 | 打包交付 |

---

## 九、协作规则

1. **一个变量一次提交**：任何人不得在一次提交里改两件事，否则回归失败无法归因。
2. **目录即所有权**：`human/` 只有 A 改，`pvp/` 只有 B 改，`core/`+`infra/` 只有 C 改。
3. **碰撞处理**：需要改别人的 hook 语义时，提 issue 给 C 线改 `hooks.py`，不自行动手。
4. **结论必须带数字**：不接受"感觉更稳了"。每条结论附四档分或 ≥15 局的胜率。
5. **每日一句话同步**：今天改了什么、回归结果、明天做什么。

---

## 十、三条红线（今天用一整天买来的）

1. **分支没触发 = 改动没发生**。上线前必须看 `branch_cov` 覆盖率（今天的教训：闸门 0.80 让一半真人局没进分支）。
2. **收紧条件会砍总伤害**。命中率涨 7 个点、总命中掉 42% 的那次，实战直接崩（0 伤害那局就是这么来的）。
3. **两个战场的最优距离相反**。人机 boss 在 2~3 格命中 79%，真人 2~3 格是唯一有效带。任何跨战场复用前先分档验证。
