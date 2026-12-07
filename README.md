# AI B2B 供应链智能交易平台

版本：0.2.0（2026-12-07）｜阶段：P1 基础工程已实现并验证

## 当前能力

- 模块化单体 FastAPI + SQLAlchemy + Alembic，PostgreSQL 为正式事实源。
- React + TypeScript 三端 Web：内部管理端、供应商端、采购商端，PC/H5 响应式。
- 企业、供货/采购关系、成员、岗位、邀请注册、仅微信联系人和会话撤销。
- 登录认证、角色权限、企业数据隔离、登录限流、审计、幂等命令。
- 微信身份一次性验证/解绑、唯一有效专属群、群证据、成员映射、设备登记。
- 本地 Agent v1 通信协议、Mock Adapter 与默认关闭的 wxautox4 Plus Adapter。
- PostgreSQL 事务 Outbox、Inbox 去重、Worker、任务/设备租约和未知发送结果保护。
- Docker Compose：PostgreSQL、Redis、RabbitMQ、LocalStack S3、API、Worker、三端 Web。

所有真实微信发送、付款和物流副作用保持关闭。Mock 测试通过不代表 wxauto 生产能力验收。

## 快速启动

```bash
cp .env.example .env
pnpm install --frozen-lockfile
cd services/backend && uv sync --all-extras
cd ../..
docker compose up -d --build
```

打开 <http://127.0.0.1:8080/>。三端入口：

- 内部管理端：<http://127.0.0.1:8080/admin/>
- 供应商端：<http://127.0.0.1:8080/supplier/>
- 采购商端：<http://127.0.0.1:8080/customer/>

合成演示账号：`admin@demo.local`、`supplier@demo.local`、`customer@demo.local`，统一密码 `DemoPass123!`。不得用于生产。

## 本地开发

```bash
pnpm dev:admin       # 5173
pnpm dev:supplier    # 5174
pnpm dev:customer    # 5175
cd services/backend && uv run uvicorn app.main:app --reload
```

SQLite 是基础设施不可用时的开发/测试降级模式；PostgreSQL 迁移与冒烟证据见 [PROGRESS](docs/PROGRESS.md)。

## 验证

```bash
cd services/backend && uv run pytest
cd apps/desktop-agent && uv run pytest
pnpm typecheck && pnpm test && pnpm build
PLAYWRIGHT_CHANNEL=chrome pnpm test:e2e
PLAYWRIGHT_CHANNEL=chrome pnpm test:e2e:compose
```

## 文档索引

需求与规则：[PRD](docs/PRD.md)、[REQUIREMENTS](docs/REQUIREMENTS.md)、[BUSINESS_RULES](docs/BUSINESS_RULES.md)。
工程：[ARCHITECTURE](docs/ARCHITECTURE.md)、[DATABASE](docs/DATABASE.md)、[API](docs/API.md)、[DEPLOYMENT](docs/DEPLOYMENT.md)。
治理：[SECURITY](docs/SECURITY.md)、[PERMISSIONS](docs/PERMISSIONS.md)、[TESTING](docs/TESTING.md)。
执行：[TASKS](docs/TASKS.md)、[PROGRESS](docs/PROGRESS.md)、[DECISIONS](docs/DECISIONS.md)、[CHANGELOG](docs/CHANGELOG.md)。

根目录 `AGENTS.md` 是所有 AI 编程任务的约束；`requirements.json` 是机器可读需求状态源。
