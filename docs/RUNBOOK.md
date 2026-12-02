# v0.3.0 安装、启动与复现

全部命令在解压后的 CloudScope 项目根目录执行。建议 Node.js 20+、Python 3.12+ 和 uv。

## 完整构建后以一个端口运行

```powershell
uv venv --python 3.12
uv pip install --python .venv/Scripts/python.exe -r server/requirements.txt
npm ci
.venv/Scripts/python.exe server/simulation/generate.py
npm run build
.venv/Scripts/python.exe server/serve.py
```

访问 **http://127.0.0.1:5100/#/login**。Waitress 同时提供已构建页面与 API，不需要额外开启前端开发服务。第一次启动会创建独立运行库、建立索引和日特征汇总；看到 `CloudScope ready` 再打开页面。默认只监听本机。

公开演示账号 `admin`、`analyst`、`approver`、`handler`、`auditor`，密码 `CloudScopeDemo!2026`。账号权限不同；`analyst` 只可访问晨曦分区，`handler` 只处理本人负责工单。初次初始化前可设置 `CLOUDSCOPE_INITIAL_ADMIN_PASSWORD` 自定义管理员密码。

种子生成器遇到已有 `data/public_demo_v3` 会拒绝覆盖，不需要每次重启都生成。需要另一套数据时使用新目录，并设置后端 `CLOUDSCOPE_SIMULATION_DIR`；运行库通过 `CLOUDSCOPE_RUNTIME_DB_PATH` 指定。种子与运行库分离，数据库和会话都不进入源码发布包。

本版数据结构为 3.0，使用新的种子目录和 `server/runtime_cloudscope_v3.sqlite3`；升级时重新生成数据，不沿用之前的运行库。自定义路径也需指向本版生成的数据。

Linux/macOS 将 `.venv/Scripts/python.exe` 改为 `.venv/bin/python`。

## 前端开发模式

后端继续运行上面的 `server/serve.py`；另开终端：

```powershell
npm run serve
```

访问 **http://localhost:8082**，开发代理将 `/api` 转到 5100。若更改后端端口，也要修改 `vue.config.js` 的代理目标。使用 HTTP；本地服务未配置 HTTPS 证书。

## 可选 AI 与运行参数

在启动后端的同一个终端设置变量，不把真实值提交到仓库：

```powershell
$env:DASHSCOPE_API_KEY='你自己的百炼密钥'
$env:CLOUDSCOPE_AI_MODEL='qwen-plus'
$env:CLOUDSCOPE_THREADS='16'
$env:CLOUDSCOPE_PORT='5100'
.venv/Scripts/python.exe server/serve.py
```

`.env.example` 仅作说明，不会自动加载。无密钥时业务功能仍可运行；主动生成分析才请求模型，读取已存报告不调用模型。本版验证使用模拟模型响应，没有附带密钥或发起计费调用。

WSGI 入口默认启用本机 SQLite WAL；`CLOUDSCOPE_SQLITE_WAL=0` 保持现有日志模式，不会主动把已经启用的 WAL 改回回滚日志。线程数可配置，但增加线程不能解决数据库单写者与长任务问题。多实例及 PostgreSQL/队列迁移尚未实现。

## 检查、聚合重建和性能测试

```powershell
.venv/Scripts/python.exe -m unittest discover -s server -p test_*.py -v
npm run test:frontend
npm run lint
npm run build
.venv/Scripts/python.exe scripts/release.py check
```

若手工更改了模拟采样：

```powershell
.venv/Scripts/python.exe server/rebuild_read_models.py
```

它重建展示聚合并更改聚合版本，不改变风险分级算法。原始采样变化应同时维护其业务数据版本；本演示未提供持续采集服务。

规模实验使用额外依赖与独立输出：

```powershell
uv pip install --python .venv/Scripts/python.exe -r server/requirements-performance.txt
.venv/Scripts/python.exe scripts/generate_scale_data.py --days 14 30 150
.venv/Scripts/python.exe scripts/benchmark_scale.py --days 150 --concurrency 1 8 32 --skip-bootstrap --ui-views --output artifacts/performance/ui-check
```

为多个数据集、运行库和临时文件预留至少 4 GiB 磁盘空间。默认资源数为 24 集群、360 服务；扩展的是历史采样天数，不能写成数百万服务实例。结果和限制见 [MIGRATION_REPORT.md](MIGRATION_REPORT.md)。
