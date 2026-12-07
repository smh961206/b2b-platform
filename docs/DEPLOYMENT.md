# 部署与运行保障

## 1. P1 本地方案

开发、测试/模拟、生产必须隔离数据库、对象存储、凭据和微信设备。P1 Compose 只用于本地开发：

| 服务 | 镜像/端口 | 用途 |
|---|---|---|
| PostgreSQL 16 | `127.0.0.1:5432` | 正式事实源、Outbox/Inbox |
| Redis 7 | `127.0.0.1:6379` | 登录限流及后续缓存基座 |
| RabbitMQ 3.13 | `5672`，管理端 `15672` | 可替换事件传输 |
| LocalStack 4.9.2 | `127.0.0.1:4566` | S3 兼容对象存储 |
| API | `127.0.0.1:8000` | FastAPI |
| Worker | 内部 | Outbox 轮询/Inbox 去重 |
| Web/Nginx | `127.0.0.1:8080` | `/admin/`、`/supplier/`、`/customer/` |

MinIO 当前 Docker Hub 仓库不可访问，因此按 D21 使用固定 LocalStack 版本。业务侧只通过 `BlobStorage` 适配器使用 S3 API。

## 2. 启动

```bash
cp .env.example .env
docker compose up -d --build
docker compose ps
curl http://127.0.0.1:8080/health
```

API 容器启动时执行：

```bash
uv run alembic upgrade head
uv run python -m app.seed
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000
```

合成演示数据可重复执行，不应在生产运行。生产环境禁止使用 `.env.example` 中的任何默认密码。

## 3. 健康检查

- API：`GET /health` 必须返回 `mock_only`，除非生产审批显式开启真实副作用。
- PostgreSQL：`pg_isready` 及 Alembic `current` 为 head。
- Redis：`PING`。
- RabbitMQ：`rabbitmq-diagnostics ping`。
- 对象存储：`_localstack/health` 及初始化桶存在。
- Worker：日志出现 `outbox worker started`；监控 Outbox PENDING/FAILED 与 Inbox 唯一冲突。
- Web：三端入口返回 HTML，登录通过 Nginx `/api/v1` 代理。

## 4. 当前验证证据

2026-12-07 已实际启动完整 Compose，所有容器健康。PostgreSQL 迁移 `e46c99f410aa` 创建 28 张表；Redis、RabbitMQ、S3 完成读写/连接；Admin/Supplier/Customer 入口均 HTTP 200；Compose 浏览器 E2E 4/4 通过。详见 PROGRESS。

## 5. 生产待办

- TLS、真实域名、秘密管理、网络分段、备份与恢复演练。
- 对外关闭 PostgreSQL/Redis/RabbitMQ/对象存储管理端口。
- 启用管理员 MFA、外部企业成员交接和审批职责分离。
- 选择已签约对象存储、监控告警、OpenTelemetry、Prometheus/Grafana。
- Windows wxauto 设备独立交互桌面，只能主动连接云端；版本、授权、补丁和实机证据先归档再灰度。
- 数据库迁移遵循先扩展后收缩；外部发送/付款结果未知时禁止自动重放。

## 6. CI

CI 包含：Python Ruff/测试、前端类型/单测/构建、Compose 配置校验、Playwright Chromium E2E。生产发布仍需人工审批、迁移回退方案和外部能力证据。
