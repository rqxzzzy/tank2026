# 数据不进 git：回放与数据集的共享方式

## 体积

| 目录 | 大小 | 说明 |
|---|---|---|
| `replays_ladder/` | 32 MB | 1013 局真人天梯回放（**最重要的资产**） |
| `replays_today/` | 2.4 MB | 当天回放 |
| `datasets/` | 46 MB | boss / 各档人机采集 |
| `work/` | 168 MB | 旧版本 bot（只保留需要复用的几个） |

## 推荐方案（按简单程度排序）

### 方案 1：网盘定版 zip（最省事）
一人打包、上传、发链接，命名带日期和哈希：
```
data-20261201.zip   md5: ...
```
解压到 `D:\data\`，代码里用环境变量指定路径：
```
TANK_DATA=D:\data
```
适合：数据不常更新、三人不常同时在线。

### 方案 2：Syncthing（实时同步，推荐长期用）
- 一台机器开文件夹 `D:\data`，另外两台加入
- 优点：改完立刻同步、无需上传、无流量限制
- 注意：只用一台机器采集时最干净（同账号只能挂一个 client）

### 方案 3：Git LFS（数据要跟着 commit 走时）
```bash
git lfs install
git lfs track "data/**/*.json"
```
免费额度 1 GB / 流量 1 GB·月，78 MB 数据够用，但流量容易超，不推荐天天拉。

## 目录约定

代码里**不要写死 D:\seedcup**，统一：

```python
import os
DATA = os.environ.get("TANK_DATA", r"D:\data")
```

## 回放格式（两种，别搞混）

| 来源 | 后缀 | 打开方式 | 备注 |
|---|---|---|---|
| 平台 REST/WS 抓取 | `.json` | `json.load` | `match.red.name` 是队伍名 |
| 本地 client `--replay-dir` | `.json.gz` | `gzip.open(...)` + `json.load` | `match.red.name` 恒为「我方」 |

帧结构：`frames[i] = [tick, red[12], blue[12], shells, ?]`
`state = [x, y, heading(度), hp, ?, reload(tick 0~15), ...]` ← **reload 在索引 5**
`shells[j] = [x, y, vx, vy, owner]` ← owner 0=红 1=蓝，vx/vy 是单位方向（模长 1，实际 1.2 格/帧）
