# 数语 ShuYu · 自然语言数据分析智能体

> 用一句话问数据，自动生成 SQL、跑出结果、画出图表，并给出带数字的业务结论。

《大数据导论》结课作业 · 大数据 2611 · 席润钊（312620021112） · 李雅晟

> 可部署成公网网站：见 [部署指南](docs/部署指南.md)（Dockerfile / Render / Railway / Fly 均已备好）

![主界面](docs/figures/ui_home.png)

---

## 1. 这是什么

一个**能听懂中文、直接查库出图**的数据分析智能体。用户不需要会 SQL，只要把问题说清楚：

> 「618 和双 11 哪个卖得好？」
> 「再看一下按渠道拆开。」

系统在 2～3 秒内完成：意图识别 → 多轮改写 → 语义检索 → SQL 生成 → 安全校验 → 执行 →
可视化决策 → 洞察生成 → 流式返回，全过程对用户透明可查（SQL、耗时、命中表、Token 消耗全都能看）。

**核心数字**

| 指标 | 数值 |
|---|---|
| 底层数据 | 6 张表 + 2 视图，**1,600,600 行**，2024 全年 |
| 查询引擎 | DuckDB 列式引擎，全表聚合 **2.2 ms**，三表关联 **20.6 ms** |
| 大模型 | DeepSeek（OpenAI 兼容协议，可换成任意兼容模型） |
| 评测表现 | 45 题中文评测集，执行准确率 **95.6%**，平均响应 **2.4 s** |
| 测试覆盖 | **41 项**单元测试全部通过 |
| 安全 | 4 道 SQL 校验 + 只读连接，11 类攻击测试全部拦截 |

---

## 2. 快速开始

```bash
cd shuyu

# 1) 安装依赖（首次）
python3 -m venv ../.venv
../.venv/bin/pip install -r requirements.txt

# 2) 配置大模型 Key（编辑 .env）
cp .env.example .env       # 不存在时手工新建亦可
#   SHUYU_LLM_BASE_URL=https://api.deepseek.com/v1
#   SHUYU_LLM_MODEL=deepseek-chat
#   SHUYU_LLM_API_KEY=sk-xxxxxxxx

# 3) 启动（前台运行，关掉终端即停止）
bash scripts/start.sh

# 或者：后台常驻（关掉终端也不停，推荐）
bash scripts/serve.sh        # 启动
bash scripts/status.sh       # 查看状态
bash scripts/stop.sh         # 停止
```

打开 <http://127.0.0.1:8848> 即可。

另外有一个独立的**产品展示页** <http://127.0.0.1:8848/showcase>：
滚动驱动的长页面——巨幅宋体标题、WebGL 透视网格、数字翻滚、深色幕、
**真实界面 3D 透视展示**、**分题型准确率滚动图表**、速度感应跑马灯。
适合做演示视频的开场或单独展示。

> 数据库文件 `shuyu.duckdb` 已随项目提供（45 MB）。
> 若需重新生成：`../.venv/bin/python data/build_dataset.py && ../.venv/bin/python data/build_db.py`

---

## 3. 它能做什么

| 能力 | 说明 |
|---|---|
| 自然语言查询 | 口语化提问，自动容忍省略与指代 |
| 多轮追问 | 「再看一下按月的变化」能继承上一轮的条件与指标 |
| 自动可视化 | 按结果形态自动选图：KPI / 折线 / 柱状 / 饼图 / 散点 / 明细 |
| 结论与建议 | 输出带具体数字的 2～4 条洞察，并推荐 3 个下钻问题 |
| 过程可解释 | SQL、执行轨迹、命中表、召回示例、Token 消耗全透明 |
| 结果导出 | 一键导出 CSV、图表 PNG |
| 语音输入 | 支持浏览器语音识别（Chrome / Edge） |
| **多数据源接入** | 上传 CSV / Excel（支持多 Sheet），自动剖析字段并生成该数据集的语义层，一键切换 |
| **可切换模型** | 顶栏在 DeepSeek V3 / R1 之间切换，选择会记住并随每次提问下发 |
| **推理强度** | 输入框左上的胶囊按钮点开**圆角浮层**，四档（快速/标准/深度/极致）带跟随鼠标滑动的选中条；真实改变模型、检索规模、自愈轮数与自检 |
| **命令面板** | `⌘K` 唤起：既搜索执行「新对话 / 导出 / 表结构 / 切数据源 / 切模型 / 切强度」，也能**直接输入一句问题**用当前或深度档提问 |
| **图表下钻** | 点图表里的任意分类，自动补全成一句追问并重新查询 |
| **导出分析报告** | 一键导出含结论、图表、SQL、明细的自包含 HTML，浏览器里直接打印成 PDF |
| **表结构查看** | 数据源面板可查看每张表的字段、类型与中文说明 |
| 安全可控 | 只读、白名单、超时中断、行数上限 |

**试这些问法**（点击界面上的示例即可）：

- 2024 年每个月的成交额趋势
- 成交额最高的前五个品类
- 618 和双 11 哪个卖得好
- 不同会员等级的客单价对比
- 各渠道的转化率谁最高
- 退款率最高的品类是哪个

---

## 3.1 接入你自己的数据

点左上角的「数据源」下拉 → **上传 CSV / Excel**，系统会：

1. 识别编码（UTF-8 / GBK / GB18030）、拆解多 Sheet；
2. 清洗列名、剔除全空行列、自动推断数值与日期类型；
3. 落库为独立 DuckDB 文件（`datasets/<id>/data.duckdb`）；
4. 逐列剖析：数值范围、枚举取值、时间跨度、空值率；
5. 自动生成该数据集的**语义层**（表与字段的中文描述 + 通用 SQL 规则）；
6. 立即切换过去，直接用中文提问。

> 换一份数据不需要改一行代码。上限：单文件 120 MB、单表 80 万行。
> 想换回内置数据集，再点一次下拉选「云途商城」即可。

自动生成的语义层只保证「如实描述数据长什么样」，不理解业务含义；
若要达到内置库那样的口径精度，可在 `datasets/<id>/semantic.json` 中补充指标定义与同义词。

---

## 4. 系统架构

![架构](docs/figures/fig_arch.png)

| 层 | 职责 | 关键实现 |
|---|---|---|
| 交互层 | 对话、图表、表格、轨迹 | 原生 HTML/CSS/JS + ECharts + SSE 流式 |
| 智能体层 | 十环节任务编排 | `app/agent.py`，含自愈回路 |
| 语义层 | 表字典、指标口径、同义词、小样本 | `data/semantic.json` + BM25 检索 |
| 数据层 | 列式存储与向量化查询 | DuckDB + Parquet，只读连接 |

### 智能体工作流

![流程](docs/figures/fig_flow.png)

---

## 5. 目录结构

```
shuyu/
├── app/                    # 服务端
│   ├── main.py             # FastAPI 入口、SSE 接口、静态资源
│   ├── agent.py            # 智能体编排（10 个环节）
│   ├── llm.py              # 大模型客户端（OpenAI 兼容，流式 + 重试）
│   ├── semantic.py         # 语义层与 BM25 检索
│   ├── sqlguard.py         # SQL 安全网关（AST 白名单）
│   ├── charts.py           # 可视化决策器
│   ├── db.py               # DuckDB 执行器（超时中断）
│   ├── prompts.py          # 提示词模板
│   └── config.py           # 配置
├── data/
│   ├── build_dataset.py    # 数据集生成（160 万行，固定随机种子）
│   ├── build_db.py         # 载入 DuckDB 并建视图
│   ├── semantic.json       # 语义层：8 表/视图、11 指标、24 示例、9 规则
│   └── raw/                # Parquet 明细
├── web/                    # 前端（index.html / app.js / style.css / echarts.min.js）
├── datasets/               # 用户上传的数据集（每个一份 DuckDB + 语义层 + meta）
├── eval/                   # 评测：45 题基准 + 自动评测脚本 + 结果
├── tests/                  # 41 项单元测试
├── docs/                   # 结课报告、图表、录制脚本
├── scripts/start.sh        # 一键启动
└── shuyu.duckdb            # 数据库（45 MB）
```

---

## 6. 关键设计

### 6.1 语义层（准确率的地基）

`data/semantic.json` 把物理结构翻译成模型能懂的业务知识：

- **表字段字典**：8 张表/视图、每个字段的中文说明
- **指标口径库**：GMV、客单价、退款率、复购率、毛利率、环比……统一口径
- **同义词扩展**：「卖得最好」→「成交额 top」，「老用户」→「复购」
- **小样本示例**：24 条高质量「问题—SQL」对，按相似度召回前 3 条注入

检索用 BM25（中文按单字 + 二元组切分），毫秒级返回，只把相关上下文喂给模型。

### 6.2 双重安全护栏

大模型生成的 SQL **不可信**，执行前必须过四道关：

1. 形态校验：单条 `SELECT` / `WITH`
2. 关键字黑名单：`INSERT/UPDATE/DELETE/DROP/ATTACH/COPY...`
3. 函数黑名单：`read_csv/read_parquet/sqlite_scan...`（防任意文件读取）
4. 表名白名单：基于 `sqlglot` 语法树逐表校验（防子查询绕过）

外加自动 `LIMIT`、20 秒超时中断、DuckDB 只读连接。

### 6.3 执行自愈

SQL 执行失败时，把数据库的**原始报错**回灌给模型让它自己改，最多 2 轮；
安全拦截时同样把拦截原因回灌。失败超过阈值就如实报告，不硬凑结果。

### 6.4 可视化决策

不让模型「拍脑袋」选图，而是**由数据形态决定**：

单行数值 → 指标卡；时间列 + 数值 → 折线；分类 + 数值 → 柱状（问占比且类目少 → 环图）；
两个数值 → 散点；维度过多 → 明细表。模型的建议只在与形态相容时采纳。

---

## 7. 评测与测试

```bash
# 单元测试（41 项）
../.venv/bin/python -m pytest tests -q

# NL2SQL 评测（需要服务已启动）
../.venv/bin/python eval/run_eval.py            # 全量 45 题
../.venv/bin/python eval/run_eval.py --limit 5  # 冒烟
```

评测采用**执行结果一致（Execution Accuracy）**：智能体 SQL 与人工标准 SQL 各执行一次，
结果集一致（忽略列顺序、数值保留两位小数）即判正确。

| 题型 | 题数 | 准确率 |
|---|---|---|
| 趋势 | 6 | 100% |
| 排行 | 6 | 100% |
| 对比 | 6 | 83.3% |
| 比率 | 6 | 83.3% |
| 分布 | 5 | 100% |
| 明细 | 3 | 100% |
| 多表关联 | 8 | 100% |
| 窗口函数 | 5 | 100% |
| **合计** | **45** | **95.6%** |

---

## 8. 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/` | 前端页面 |
| GET | `/api/health` | 健康检查（含模型是否就绪） |
| GET | `/api/overview` | 数据概览 + 表目录 |
| GET | `/api/suggestions` | 推荐问题 |
| POST | `/api/chat` | **SSE 流式问答**，body：`{session_id, question, dataset?}` |
| GET | `/api/datasets` | 数据集列表与当前激活项 |
| POST | `/api/datasets/upload` | 上传数据（原始字节，`?filename=xxx.csv`） |
| POST | `/api/datasets/activate` | 切换数据集 `{id}` |
| GET | `/api/datasets/{id}/schema` | 表结构：字段名、类型、中文说明与行数 |
| GET | `/api/models` | 可切换的模型清单与默认值 |
| GET | `/api/efforts` | 推理强度档位与默认值 |
| GET | `/api/session/{sid}` | 会话历史 |
| POST | `/api/session/{sid}/reset` | 重置会话 |

SSE 事件类型：`intent`、`stage`、`rewrite`、`schema`、`sql`、`result`、`visual`、
`insight_delta`、`followups`、`error`、`done`。

---

## 9. 配置项（.env）

| 变量 | 默认值 | 说明 |
|---|---|---|
| `SHUYU_LLM_BASE_URL` | `https://api.deepseek.com/v1` | 任意 OpenAI 兼容接口 |
| `SHUYU_LLM_MODEL` | `deepseek-chat` | 模型名 |
| `SHUYU_LLM_API_KEY` | — | 必填 |
| `SHUYU_MAX_ROWS` | `2000` | 单次返回行数上限 |
| `SHUYU_QUERY_TIMEOUT` | `20` | 单条 SQL 超时（秒） |
| `SHUYU_DATASETS_DIR` | `./datasets` | 上传数据集的存放目录 |
| `SHUYU_MODELS` | `deepseek-chat\|DeepSeek V3\|…;deepseek-reasoner\|DeepSeek R1\|…` | 可切换模型清单 |
| `SHUYU_EFFORT` | `standard` | 默认推理强度（fast / standard / deep / max） |
| `SHUYU_PORT` | `8848` | 服务端口 |

---

## 9.4 推理强度的四档差异

| 档位 | 模型 | 检索表数 | 少样本 | 自愈轮数 | 额外自检 | 典型耗时 |
|---|---|---|---|---|---|---|
| 快速 | V3 | ≤2 | 1 | 0 | 否 | ~1.5 s |
| 标准 | V3 | ≤4 | 3 | 2 | 否 | ~2.5 s |
| 深度 | R1 | ≤6 | 5 | 3 | 否 | ~4 s |
| 极致 | R1 | ≤9 | 8 | 4 | **是**（审稿模型复核并可能改写 SQL） | ~7 s |

不是换皮肤：档位会改变注入的上下文规模与自愈策略，极致档还会多跑一次「自检复核」，
在轨迹页能看到多出来的那一步。

## 9.5 常见问题

**页面显示「无法连接后端服务」**
后端进程退出了（关终端、休眠、系统清理都可能）。在项目目录执行：

```bash
bash scripts/serve.sh      # 后台启动并自动打开浏览器
bash scripts/status.sh     # 确认状态
```

页面每 15 秒会探一次后端，服务恢复后点提示条里的「重试」即可，无需刷新。

**端口 8848 被占用**：`bash scripts/serve.sh 8899`，然后访问对应端口。

**启动报错**：看 `logs/server.log` 最后 20 行。

**快捷键**：`⌘K` 命令面板 · `Enter` 发送 · `Shift+Enter` 换行 · `Esc` 关闭浮层。

**改了样式但页面没变**：静态资源已加 `?v=` 版本号与服务端 `no-store`，正常刷新即可；若仍不变，强制刷新（`Cmd+Shift+R`）。

**大模型调用失败**：检查 `.env` 里的 Key 是否有效、余额是否充足；`/api/health` 会返回 `llm_ready`。

---

## 9.5 动效规范

全站统一一套时间尺度，避免"每处都不同"：

| 用途 | 时长 | 曲线 |
|---|---|---|
| 微交互（hover、按下） | 120–160ms | `ease-out` |
| 浮层出现 / 关闭 | 200–260ms | `cubic-bezier(.16,1,.3,1)` |
| 内容入场 | 600–900ms | `cubic-bezier(.16,1,.3,1)` |
| 页面转场 / 幕布 | 620–950ms | `cubic-bezier(.76,0,.24,1)` |
| 回弹（滑块、磁吸） | 260–450ms | `cubic-bezier(.34,1.3,.5,1)` |

原则：**只有"离开"和"回位"用弹性，其余一律先快后慢**。

## 9.6 性能

首屏只加载 `app.js`（60 KB）与 `style.css`（45 KB）：

- **three.js（600 KB）** 在首屏渲染完成后的空闲帧才加载，不阻塞交互
- **ECharts（1 MB）** 按需加载——只有第一次出图时才拉取
- 静态资源带 `?v=` 版本号，服务端 `Cache-Control: no-store`

对比：改造前首屏阻塞 JS 约 1.6 MB，现在约 105 KB。

## 9.7 部署成公网网站

仓库里已经准备好三种平台的部署文件，任选其一即可上线：

| 文件 | 平台 | 特点 |
|---|---|---|
| `Dockerfile` | 通用 | `docker build -t shuyu . && docker run -p 8848:8848 -e SHUYU_LLM_API_KEY=sk-xxx shuyu` |
| `render.yaml` | Render | 免费 + 自动 HTTPS，GitHub 连接后一键 Blueprint 部署 |
| `railway.json` | Railway | 自动识别 Dockerfile，有免费额度 |
| `fly.toml` | Fly.io | 可挂持久卷 `/app/datasets`，上传的数据集不会丢 |

要点：

- API Key 通过平台的环境变量注入，`.env` 已排除在镜像之外
- 服务监听 `0.0.0.0`，端口取平台注入的 `PORT`（默认 8848）
- 数据库 `shuyu.duckdb` 只读打开，48 MB 随镜像打包
- 上传的数据集落在 `SHUYU_DATASETS_DIR`（镜像内 `/app/datasets`），挂卷即持久
- 内置数据集会在首次启动时自动复制到数据目录（`scripts/docker-entrypoint.sh`）

详细步骤（含免费档休眠、持久卷、常见问题）见 **[docs/部署指南.md](docs/部署指南.md)**。

## 10. 已知限制

- 数据只覆盖 2024 年，**不存在同比**，只能做环比与年内对比；
- 语义层需人工维护，新增表要补字段说明；
- 暂不支持「先算 A 再基于 A 算 B」的复合问题；
- 评测集 45 条，样本量有限，结论的统计显著性有待扩大。
