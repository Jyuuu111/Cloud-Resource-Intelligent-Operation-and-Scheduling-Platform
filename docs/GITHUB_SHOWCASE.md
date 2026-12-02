# CloudScope · 云资源智能运维与辅助决策平台

基于 **Vue 3 + Flask + SQLite** 的全栈工程演示，将资源监测、风险分析、服务画像、时序预测、调度试算和工单闭环接入同一套数据库，并提供可选的通义千问辅助分析。

项目中的园区、分区、服务、人员及监测数据均为独立生成的虚构数据，适合学习、作品展示与工程实践。

## 页面预览

### 资源总览

统计卡、园区风险汇总与四分区卡片统一展示；风险等级同时通过文字、颜色及数量区分。点击风险卡片可下钻到对应区域和等级。

![资源总览：统计卡、分区风险与管理入口](screenshots/overview.jpg)

### 风险下钻与趋势分析

从晨曦分区高风险入口进入分析页，保留区域与风险筛选，查看原始采样口径、趋势曲线及告警明细。服务数量由后端授权范围聚合，不按当前分页记录计算。

![晨曦分区高风险集群分析](screenshots/risk-analysis.jpg)

以上为本地实际页面截图，展示的是合成数据；未配置模型时明确显示 AI 助手待启用，不展示伪造的分析结论。

## 核心功能

| 模块 | 功能 |
| --- | --- |
| 资源总览 | 授权范围统计、分区风险分布、筛选下钻 |
| 负载分析 | 异构节点容量归一化、96点风险判定、24/48/96点展示与处置闭环 |
| 预测与调度 | 日/周同期基线、MAE/RMSE/MAPE回测、容量约束试算及候选节点评分 |
| 服务画像 | 类型分布、稳定性、季节特征、群体筛选、人工复核与配额试算 |
| 工单管理 | 手工录入、CSV/XLSX预览导入、幂等去重、派单反馈、审批及档案同步 |
| 管理与AI | 角色权限、数据范围、策略配置、审计与基于白名单证据的千问解读 |

## 工程实现

- 前端使用 Vue 3、Vue Router、Pinia、ECharts、Chart.js 和 Element Plus。
- 后端使用 Python、Flask、Waitress、SQLite/WAL；openpyxl 处理表格导入，uv 管理 Python 环境。
- 页面按模块加载，列表在服务端筛选与分页，曲线使用限定时间窗口；图表统计覆盖完整匹配范围。
- 展示聚合持久化，进程内缓存包含身份、权限范围、查询参数及数据版本，具有容量上限和同键单飞机制。
- 工单提交使用幂等键、版本冲突校验及事务；权限与授权范围在后端检查。
- 千问解释已有证据与计算结果，校验引用及数值来源；不修改容量约束或自动执行资源调度。

已构造最高 **518.4万条模拟服务采样**进行单机并发测试。实体数为360个服务、24个集群，测试数据量指历史采样行数；实测方法和性能边界见 [迁移与验证报告](MIGRATION_REPORT.md)。当前未部署 PostgreSQL、Redis、任务队列或真实集群调度器。

## 快速运行

以下命令在仓库根目录执行，建议 Node.js 20+、Python 3.12+ 和 uv：

```powershell
uv venv --python 3.12
uv pip install --python .venv/Scripts/python.exe -r server/requirements.txt
npm ci
.venv/Scripts/python.exe server/simulation/generate.py
npm run build
.venv/Scripts/python.exe server/serve.py
```

访问 **http://127.0.0.1:5100/#/login**。种子目录已存在时跳过生成步骤；生成器不会覆盖旧数据。Linux/macOS 使用 `.venv/bin/python`。

公开本地演示账号：`admin`，密码：`CloudScopeDemo!2026`。管理员、区域分析员、审批员与工单处理人具有不同权限。AI 为可选功能，密钥仅从后端 `DASHSCOPE_API_KEY` 环境变量读取；仓库不提供密钥。

## 检查与发布

```powershell
.venv/Scripts/python.exe -m unittest discover -s server -p test_*.py -v
npm run test:frontend
npm run lint
npm run build
.venv/Scripts/python.exe scripts/release.py check
```

GitHub 上传使用独立源码目录，保留本文件与 `docs/screenshots` 两张配图的相对位置。发布脚本仅允许这两张经过检查的演示截图进入源码包；运行数据库、密钥、会话、日志、依赖目录和大规模生成数据均排除。

更多说明：[完整启动指南](RUNBOOK.md) · [架构与数据](../README.md) · [简历项目介绍](RESUME.md)
