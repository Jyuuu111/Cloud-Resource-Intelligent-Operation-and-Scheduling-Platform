# CloudScope · 云资源智能运维与调度平台

基于 Vue 3、Flask 和 SQLite 的全栈工程演示：将计算集群监测、节点负载均衡分析、服务画像、资源预测、调度方案试算和工单闭环接在同一套数据上，并提供可选的通义千问辅助分析。

所有园区、分区、服务、人员和监测数据均由本项目独立生成；拓扑是虚构示意，仅展示模拟资源连接与本地布局位置。此项目用于学习和工程能力展示。

## 功能

页面预览与 GitHub 展示文案见 [项目展示](docs/GITHUB_SHOWCASE.md)，包含资源总览和风险下钻两张实际截图。

当前版本 **v0.3.0**；统一资源字段与公开源码检查记录见 [源码审查说明](docs/SOURCE_REVIEW.md)。首次运行请生成本版数据。

- **资源总览**：24 个计算集群、360 个业务服务、四个虚构分区及风险下钻。
- **节点负载分析**：每日 96 点 CPU 利用率，24/48/96 点重采样，异常持续时长与可配置风险规则。
- **预测与调度**：前一日/前一周同期基线，MAE/RMSE/MAPE 历史回测；部署、扩容、迁移、下线情景试算，三个候选节点容量约束与评分排序。
- **服务画像**：关键服务、弹性任务、常规服务，波动系数及峰谷差特征，人工复核与配额试算。
- **工单闭环**：手工录入、CSV/XLSX 预览导入、幂等去重、派单、反馈、审批和档案同步。
- **管理后台**：角色与数据范围、风险及工单策略、审计记录、本地数据源检查。
- **可选大模型**：运维简报、集群诊断、调度方案解读、服务群体管理建议；证据引用验证、缓存、入库、权限隔离及过期标记。

## 技术架构

前端：Vue 3、Vue Router、Pinia、ECharts、Chart.js、Element Plus、DataV；后端：Python、Flask、标准库 sqlite3；表格导入：openpyxl；AI：百炼兼容 HTTP 接口。

```mermaid
flowchart LR
  A[Vue 业务页面] --> B[Flask API]
  B --> C[认证与数据权限]
  C --> D[(SQLite 运行库)]
  B --> E[风险规则 / 同期预测 / 候选调度]
  B --> F[证据构建与输出验证]
  F --> G[可选：通义千问]
  G --> F
  F --> D
  H[合成数据生成器] --> I[(独立演示种子库)]
  I --> D
```

## 快速启动

建议 Node.js 20 和 Python 3.12+；以下命令在仓库根目录执行。

```powershell
npm ci
uv venv --python 3.12
uv pip install --python .venv/Scripts/python.exe -r server/requirements.txt
.venv/Scripts/python.exe server/simulation/generate.py
```

生成器默认创建 `data/public_demo_v3`，固定随机种子为 424242，采样日期为 2025-01-05 至 2025-01-18。若目录已存在会拒绝覆盖；需要其他数据集时使用 `--output` 指定新目录，并设置 `CLOUDSCOPE_SIMULATION_DIR`。Linux/macOS 使用 `.venv/bin/python`。

构建后以一个端口运行完整前后端：

```powershell
npm run build
.venv/Scripts/python.exe server/serve.py
```

浏览器访问 **http://127.0.0.1:5100/#/login**。首次启动自动从合成种子库创建 `server/runtime_cloudscope_v3.sqlite3`，建立查询索引和日特征汇总，与种子库分离。开发前端时可另开终端 `npm run serve`，访问 **http://localhost:8082**，其 API 代理到 5100。完整配置与重建说明见 [RUNBOOK.md](docs/RUNBOOK.md)。

演示账号：`admin`、`analyst`（晨曦分区分析员）、`approver`（分区审批员）、`handler`（本人负责工单）、`auditor`。演示密码均为 `CloudScopeDemo!2026`，这是公开的本地演示凭据；可在初始化前通过 `CLOUDSCOPE_INITIAL_ADMIN_PASSWORD` 设置管理员密码。服务默认仅监听本机。

## 可选：启用千问

在启动后端的终端中设置：

```powershell
$env:DASHSCOPE_API_KEY="你自己的百炼密钥"
$env:CLOUDSCOPE_AI_MODEL="qwen-plus"
.venv/Scripts/python.exe server/serve.py
```

密钥只从后端环境变量读取，不随仓库提供。`.env.example` 是配置说明，服务不会自动加载它。无密钥时，其他业务可正常使用；AI 按钮显示未配置。只有主动生成分析才请求模型；查看已保存报告不请求模型。

## 数据和算法口径

- CPU 需求、实际使用量、节点容量单位为 **vCPU**；利用率单位 **%**；响应时延单位 **ms**。
- `实际 CPU = 请求 CPU − 排队 CPU`，排队量在 `[0, 请求量]` 内。
- 节点容量允许不同，先计算 `利用率 = 节点 CPU / 本节点容量 × 100%`，再计算 `偏斜度 = (最大利用率 − 最小利用率) / 最大利用率 × 100%`。
- 演示风险规则按利用率偏斜及连续/累计时长分级；属于可配置演示策略，不是行业标准。风险等级沿用原始 96 点规则结果，图表重采样不重新分级。
- 调度推荐优先选择容量可行方案，再按 `偏斜度 + 2 × max(0, 最大利用率 − 100)` 评分与节点利用率差排序。无可行方案时拒绝生成可执行工单。
- 预测使用同期统计基线，不包含训练好的深度学习模型。CPU 配额试算和候选部署都属于情景计算，没有连接真实集群调度器。
- 月度和季节画像由典型日模型生成，元数据标记来源，不代表完整年度实测。
- 大模型解释已有数据和推荐，不能改变容量约束、风险等级或自动执行变更。

## 检查与构建

```powershell
.venv/Scripts/python.exe -m unittest discover -s server -p test_*.py -v
npm run test:frontend
npm run lint
npm run build
.venv/Scripts/python.exe scripts/release.py check
.venv/Scripts/python.exe scripts/release.py pack --output ../CloudScope-github.zip
```

后端测试使用临时合成数据库和模拟 AI 响应，不调用计费模型。发布脚本只打包白名单源码，不包含本地数据库、密钥、日志、依赖、附件、构建产物或生成数据。

## 并发与数据规模测试

v0.2.0 已将六个业务页面切换为模块读取，列表在服务端筛选与分页，图表独立汇总；配额试算使用时间窗口 API，保存返回精简确认后刷新当前模块。已增加持久化日特征、身份/权限/版本隔离的有界单飞缓存，AI 卡片也按场景读取证据。旧 bootstrap 保留兼容，当前前端不再调用。最新实测与限制见 [迁移与验证报告](docs/MIGRATION_REPORT.md)，迁移前基线与后续架构方案见 [规模分析](docs/SCALABILITY_REPORT.md)。

```powershell
uv pip install --python .venv/Scripts/python.exe -r server/requirements-performance.txt
.venv/Scripts/python.exe scripts/generate_scale_data.py --days 14 30 150
.venv/Scripts/python.exe scripts/benchmark_scale.py --days 14 30 150 --concurrency 1 8 32
.venv/Scripts/python.exe scripts/benchmark_scale.py --days 150 --concurrency 1 8 32 --skip-bootstrap --ui-views --output artifacts/performance/ui-check
```

先完成上面的演示种子生成。默认数据和结果写入 `artifacts/performance`；重复运行需用 `--output` 指定新目录，预留至少 4 GiB 磁盘空间。

项目简历介绍、技术亮点及面试说明见 [RESUME.md](docs/RESUME.md)。性能数字来自模拟数据与单机短时测试，没有声明生产容量或已部署分布式组件。

## 目录

```text
src/                 页面、图表、权限指令和接口封装
server/              Flask API、授权、策略、工单与 AI
server/simulation/   资源数据生成、验证、预测与调度
scripts/             发布检查、源码打包与规模测试
docs/                架构与数据说明
public/              HTML 入口及原创 SVG 图标
patches/             第三方依赖兼容修补
```

## GitHub 上传

从本项目目录初始化一个新仓库，先运行发布检查，再提交源码。也可直接解压 `CloudScope-github.zip` 后上传其内容。不要上传父目录或本机运行目录。CI 工作流会验证后端、前端算法、发布边界和前端构建；不需要 AI 密钥。
