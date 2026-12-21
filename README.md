# 区块链与数字货币 · 作业二：图算法与社交网络分析

- 课程：区块链与数字货币（2026 秋）
- 实验平台：TuGraph 4.5.2（教师测试实例 `http://114.55.152.152:7070`，Bolt `114.55.152.152:7687`）
- 选用算法：**PageRank（网页排序 / 图的中心性）**
- 数据集：**Bitcoin OTC 场外交易信任网络**（Stanford SNAP `soc-sign-bitcoin-otc`）
- 说明：本仓库使用与作业一相同的数据集，但研究问题、算法与代码完全不同；作业一关注图数据库基本操作与 Cypher 查询，本作业关注用图算法解决信任网络中的真实问题。

---

## 一、问题设计与实际意义（5 分）

### 1. 从课件算法中选择

课件第 2 页列出了本节涉及的算法：路径查找、图遍历、图的中心性、社区检测、网络鲁棒性、相似度、链接预测、节点嵌入、图神经网络。我选择**图的中心性算法中的 PageRank**，对应课件第 7 页「图的中心性：典型算法 PageRank」，并用**自定义 Python 存储过程**（课件第 7 页明确提示「代码示例 ceshi_pagerank.py」）在 TuGraph 上实现。

### 2. 设计的问题

> **在 Bitcoin OTC 场外交易信任网络中，哪些用户是"影响力最大"的核心节点？这些高影响力节点是否真的值得信任？**

具体而言，把每个用户看作顶点，把"用户 A 给用户 B 打分"看作一条有向边 `A → B`，用 PageRank 计算每个用户的重要性排名，再回查排名靠前用户的信任质量（收到的评分均值、正/负评分构成），回答两个子问题：

1. **识别核心节点**：PageRank 排名 Top-K 的用户是谁？他们的 PageRank 得分是多少？
2. **验证影响力≠声誉**：PageRank 高的用户，收到的评分是否一定正面？高影响力但高差评的用户是否更值得警惕？

### 3. 实际意义

Bitcoin OTC 是一个去中心化的场外交易平台，没有中央机构背书，交易双方只能依赖**历史信任评价**建立合作。在这个网络中：

- **高 PageRank 用户**意味着他被大量用户评价、且评价他的用户本身也较重要——他处于信任传播的关键枢纽位置，往往是活跃的交易中介、信誉良好的商户，或者（反面情形）被大量卷入争议的高风险账号。
- 单纯看"被评价次数"（入度）无法区分**正向声誉**与**大量差评**：一个被 300 人打 1 分的用户和一个被 300 人打 9 分的用户，入度相同但性质完全相反。PageRank 结合信任质量分析，能帮平台和新用户：
  - 快速找到**可信赖的交易对手**与高声誉中介；
  - 发现"高影响力但差评集中"的**潜在风险账号**，辅助反欺诈与风控；
  - 为后续的信任传播、推荐系统提供节点重要性特征。

这正是"图的中心性"算法在数字货币社交网络中的典型落地场景。

---

## 二、详细实验步骤（5 分）

### 步骤 1：数据集准备与分析

数据集来自 Stanford SNAP 的 `soc-sign-bitcoin-otc`，原始文件 `soc-sign-bitcoinotc.csv.gz`，每行格式为 `src,dst,rating,time`（无表头）。用 [`scripts/prepare_data.py`](scripts/prepare_data.py) 预处理为 TuGraph 可导入的两份 CSV。数据集统计：

| 指标 | 数值 |
| --- | --- |
| 用户节点数 | 5,881 |
| 信任评价边数 | 35,592（导入后库内计数 35,593） |
| 正评分（rating > 0） | 32,030 |
| 负评分（rating < 0） | 3,563 |
| 评分区间 | −10 ~ +10 |
| 时间跨度 | 2010-11-08 ~ 2016-01-25 |
| 自环 | 0 |

正评分占约 90%，反映场外交易信任网络"总体正向、少数严重失信"的声誉机制特征。

### 步骤 2：图模型设计

| 元素 | 标签 | 属性 | 说明 |
| --- | --- | --- | --- |
| 顶点 | `user` | `id`（INT64，主键） | Bitcoin OTC 用户 |
| 边 | `Trust` | `rating`（INT64）、`ts`（DOUBLE）、`datetime`（STRING） | `src` 用户对 `dst` 用户的信任评价，方向为评分者 → 被评者 |

导入配置文件见 [`import/import.json`](import/import.json)。教师测试实例的 `lab2` 图项目已按此模型导入完整数据，可通过 Cypher 核验：

```cypher
MATCH (n:user) RETURN count(n) AS num_users;        -- 5881
MATCH ()-[e:Trust]->() RETURN count(e) AS num_edges; -- 35593
```

### 步骤 3：PageRank 算法原理

PageRank 的核心思想是：**一个节点的重要性，取决于指向它的节点的数量和重要性**。在信任网络中，"被很多高声誉用户评价"的用户，PageRank 值更高。迭代公式：

```
PR(v) = (1 − d)/N  +  d · Σ_{u→v} PR(u) / outdeg(u)
```

其中：
- `d` 为阻尼系数（本实验取 0.85），表示用户以概率 d 沿信任边跳转、以概率 1−d 随机跳到任意用户；
- `N` 为节点总数，初始值 `PR(v) = 1/N`；
- `outdeg(u)` 是节点 u 的出度，u 把自己的 PageRank 值平均分摊给所有出边邻居；
- 对出度为 0 的悬挂节点，把其权重均匀分配给全图，保证概率总和为 1；
- 迭代直到 L1 变化量小于 `1e-6` 或达到最大迭代次数。

与"入度（被评价次数）"相比，PageRank 是**加权且递归**的：来自重要用户的评价权重更高，因此更能反映真实的声誉影响力。

### 步骤 4：实现存储过程并加载到 TuGraph

存储过程源码见 [`procedures/pagerank_lab2.py`](procedures/pagerank_lab2.py)，基于课件提供的 `ceshi_pagerank.py` 思路，用 TuGraph Python Plugin v1 的 `db.CreateReadTxn()` / `GetVertexIterator()` / `GetOutEdgeIterator()` API 遍历全图。输入参数为 JSON：`{"max_iter":30,"damping":0.85,"top_k":20}`。

通过 REST API 上传（`scripts/tugraph_client.py` 封装了全过程）：

```
POST /db/lab2/python_plugin
{"name":"pagerank_lab2","read_only":true,"code_base64":["<base64源码>"],"code_type":"py","version":"v1"}
```

加载成功后插件列表返回：

```json
[{"code_type":"py","name":"pagerank_lab2","read_only":true,"version":"v1"}]
```

### 步骤 5：运行算法，得到真实结果

调用存储过程（`POST /db/lab2/python_plugin/pagerank_lab2`），一次运行耗时约 **1.71 秒**，返回 Top-20 结果。完整原始结果保存在 [`results/experiment_results.json`](results/experiment_results.json)。

**运行结果展示**（真实 REST API 返回，终端样式图）：

![PageRank API 运行结果](figures/api_result_pagerank.svg)

PageRank Top-15 可视化：

![PageRank Top-15](figures/pagerank_top15.svg)

Top-15 详细结果（uid = 业务用户编号，vid = 图内部 ID）：

| 排名 | uid | PageRank | 被信任次数(入度) | 平均评分 | 正/负入边 |
| --- | --- | --- | --- | --- | --- |
| 1 | 35 | 0.015024 | 535 | 1.8991 | 535 / 0 |
| 2 | 2642 | 0.010767 | 412 | 2.5267 | 411 / 1 |
| 3 | 1810 | 0.006968 | 311 | 0.7395 | 270 / 41 |
| 4 | 2028 | 0.006755 | 279 | 0.7240 | 234 / 45 |
| 5 | 7 | 0.005912 | 216 | 2.8426 | 216 / 0 |
| 6 | 905 | 0.005366 | 264 | 0.6098 | 226 / 38 |
| 7 | 1953 | 0.005083 | 165 | 1.5273 | 153 / 12 |
| 8 | 1 | 0.005025 | 226 | 3.5442 | 226 / 0 |
| 9 | 4172 | 0.004765 | 222 | 2.1261 | 211 / 11 |
| 10 | 4197 | 0.004664 | 203 | 2.0493 | 203 / 0 |

### 步骤 6：结果含义分析

**① 核心节点被成功识别。** 排名第 1 的 uid=35 用户 PageRank 得分 0.0150，被 535 个用户评价且**全部为正向**（平均 1.90 分）；排名第 2 的 uid=2642 被 412 人评价、平均 2.53 分。这两位是网络中公认的高声誉枢纽，符合 PageRank 的预期——被大量用户信任、且信任他的用户本身也有影响力。

**② 高影响力 ≠ 高声誉，这是本实验最有价值的发现。** 排名第 3、4 的 uid=1810、uid=2028，PageRank 很高，但平均评分只有 0.74 / 0.72，且分别收到 **41 条和 45 条负评**。同理 uid=905 有 38 条负评。也就是说，这些人"被大量评价"很大程度上是因为**争议**而非好评。若只用入度做排名（见 [`figures/indegree_top15.svg`](figures/indegree_top15.svg)），无法区分他们与 uid=35、uid=7 这类"零差评"用户；而 PageRank 结合评分质量分析后，可以把"高声誉核心"与"高争议中心"区分开来，为风控提供更有价值的信号。

**③ PageRank 与入度的对比。** 见 [`figures/pagerank_vs_indegree.svg`](figures/pagerank_vs_indegree.svg)：两者整体正相关（被评价越多通常越重要），但 PageRank 会因评价者的重要性不同而对排序做调整——它衡量的是"信任传播中的影响力"，而不是简单的"人气计数"。

**④ 参数敏感性。** 见 [`figures/damping_sensitivity.svg`](figures/damping_sensitivity.svg)：damping 取 0.5 / 0.85 / 0.95 时，Top-1 始终是 uid=35，Top-5 成员基本稳定，说明结果对阻尼系数不敏感、结论稳健。

```
damping=0.50: Top1 uid=35 score=0.012737
damping=0.85: Top1 uid=35 score=0.015024
damping=0.95: Top1 uid=35 score=0.014040
```

### 步骤 7：可复现方式

```bash
# 1) 预处理数据（如需本地重建图项目）
python scripts/prepare_data.py

# 2) 按 import/import.json 在 TuGraph 中建模并导入 user.csv / rates.csv

# 3) 一键运行完整实验：登录 -> 加载存储过程 -> 多参数运行 -> 结果分析 -> 生成图表
python scripts/run_experiment.py

# 4) 生成终端样式的结果展示图
python scripts/make_console_svg.py
```

> `scripts/tugraph_client.py` 仅依赖 Python 标准库，封装了登录、Cypher 查询、插件加载与调用；连接参数指向教师提供的测试实例，使用时按需替换。

---

## 三、学习和使用 TuGraph 平台的感受（5 分）

1. **图模型比关系表更贴合信任网络。** 在关系数据库里，"谁信任谁"需要一张评分表，多跳查询（"朋友的朋友是否可信"）要反复自连接；而 TuGraph 用 `user` 顶点和 `Trust` 边直接表达关系，`MATCH ()-[e:Trust]->(n)` 一条语句就能统计入度、评分质量，建模直观、查询简洁。

2. **Cypher 语言学习曲线平缓。** 语法接近自然语言，`MATCH ... WHERE ... RETURN` 配合聚合函数与 `WITH` 管道，能快速完成"统计每个用户收到的正负评分"这类分析。对有 SQL 基础的同学非常友好。

3. **存储过程机制是亮点，也是需要适应之处。** 教师实例默认开启插件功能，可以把 PageRank 这类算法以 Python 脚本上传到服务端执行（`enable_plugin=true`）。编写时用 TuGraph 提供的 `db.CreateReadTxn()` / `GetVertexIterator` / `GetOutEdgeIterator` API 遍历图，比在客户端拉取全图数据再计算高效得多。但初次使用时，REST 接口的字段名（`code_base64`、`read_only`、`version` 等）需要对照源码确认，调试略费时间——这也促使我认真阅读了 TuGraph 的 REST API 源码。

4. **Web 工作台与 CLI/REST 互相补充。** Web 界面适合建模、导入和可视化查看结果；而批量加载插件、自动化多次运行、抓取精确 JSON 结果则用 REST API / 脚本更高效。两者结合能兼顾"直观操作"和"可复现实验"。

5. **对图算法的认识更具体。** 课堂上 PageRank、LPA、Node2Vec 是抽象公式；在真实 Bitcoin OTC 数据上跑一遍后，我体会到"算法结果必须结合业务解释"——比如高 PageRank 不一定是好人，要结合评分质量才能下结论。这种"算法 + 领域知识"的分析思路，是本次实验最大的收获。

6. **遇到的实际问题与解决。** 本机无法直接部署 Docker、第三方 Python 库安装受限，我改用教师提供的在线测试实例，并用 Python 标准库封装 REST 客户端完成全部操作，保证了实验在没有本地环境的情况下依然可完成、可复现。

---

## 四、提交（5 分）

- GitHub 仓库地址：**https://github.com/LehanYang/cufe-blockchain-lab2**
- 学习通回答：提交本报告链接（即上面的仓库地址）。

报告、代码、数据、运行结果与全部图表均保存在该仓库中，可直接点开 README 查看；
仓库另附 `scripts/push_to_github.py`，用于在本机网络受限（github.com 的 git 端点不通、
但 api.github.com 可达）时通过 GitHub REST API 一键创建仓库并上传全部文件。

---

## 五、仓库文件说明

| 路径 | 内容 |
| --- | --- |
| `README.md` | 本实验报告 |
| `data/soc-sign-bitcoinotc.csv.gz` | 原始数据集（Stanford SNAP） |
| `import/import.json` | TuGraph 图模型与导入配置 |
| `import/user.csv` / `import/rates.csv` | 预处理后的导入文件 |
| `scripts/prepare_data.py` | 从 gz 生成导入 CSV |
| `scripts/tugraph_client.py` | 纯标准库的 TuGraph REST 客户端 |
| `scripts/run_experiment.py` | 一键运行完整实验并导出结果/图表 |
| `scripts/make_console_svg.py` | 生成终端样式的结果展示图 |
| `scripts/push_to_github.py` | 通过 GitHub REST API 一键建仓并上传全部文件 |
| `procedures/pagerank_lab2.py` | PageRank 存储过程源码 |
| `cypher/queries.cypher` | 配套 Cypher 查询语句 |
| `results/experiment_results.json` | TuGraph 真实运行结果（完整原始数据） |
| `figures/*.svg` | 结果可视化图表 |
