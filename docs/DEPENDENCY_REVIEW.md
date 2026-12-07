# 依赖与许可证审查（P1）

日期：2026-12-07。以下为直接依赖。精确传递依赖以锁文件为准；许可证来自上游包声明，正式发布前仍需生成 SBOM 并由法务复核。

## Python 后端

| 依赖 | 锁定版本 | 用途 | 上游声明许可证 |
|---|---:|---|---|
| FastAPI | 0.165.2 | HTTP/OpenAPI | MIT |
| Uvicorn | 0.55.0 | ASGI 服务 | BSD-3-Clause |
| SQLAlchemy | 2.1.10 | ORM/事务 | MIT |
| Alembic | 1.20.1 | 数据库迁移 | MIT |
| psycopg | 3.3.9 | PostgreSQL 驱动 | LGPL-3.0 |
| Pydantic Settings | 2.16.4 | 类型化配置 | MIT |
| pwdlib + Argon2 | 0.4.2 + 25.1.0 | 密码哈希 | MIT |
| PyJWT | 2.15.1 | 会话令牌签名 | MIT |
| Redis Python | 6.4.0 | 限流/缓存 | MIT |
| pika | 1.5.1 | RabbitMQ 传输 | BSD-3-Clause |
| boto3 | 1.44.19 | S3 API | Apache-2.0 |
| pytest | 8.4.2 | 测试 | MIT |
| Ruff | 0.17.6 | 静态检查/格式化 | MIT |

## Web 与 Agent

| 依赖 | 锁定版本 | 用途 | 上游声明许可证 |
|---|---:|---|---|
| React / React DOM | 19.3.1 | UI 运行时 | MIT |
| Ant Design | 6.7.3 | 企业级 UI | MIT |
| Ant Design Icons | 6.3.4 | 图标 | MIT |
| TanStack Query | 5.108.6 | 服务端状态 | MIT |
| React Router | 7.18.7 | 路由 | MIT |
| Vite | 8.4.1 | 构建 | MIT |
| TypeScript | 5.9.3 | 类型检查 | Apache-2.0 |
| Vitest | 5.1.2 | 单元测试 | MIT |
| Playwright | 1.65.2 | 浏览器 E2E | Apache-2.0 |
| httpx | 0.29.0 | 本地 Agent 传输 | BSD-3-Clause |

## 基础设施镜像

| 镜像 | 固定标签 | 用途 | 注意 |
|---|---|---|---|
| PostgreSQL | `16-alpine` | 事实数据库 | PostgreSQL License |
| Redis | `7-alpine` | 限流 | 需按实际版本确认再分发条款，仅本地开发 |
| RabbitMQ | `3.13-management-alpine` | 消息传输 | MPL-2.0 |
| LocalStack | `4.9.2` | 本地 S3 | 社区版条款/许可须在部署前复核，仅开发测试 |
| Python | `3.12-slim` | API/Worker | PSF |
| Node | `22-alpine` | Web 构建 | MIT |
| Nginx | `1.29-alpine` | 静态/反向代理 | BSD-2-Clause |

## 未引入

P1 未引入 wxautox4 Plus 商业包；Adapter 仅通过惰性导入保留接入口。真实包必须由项目方提供授权和兼容版本证据后，再锁定安装来源、版本、补丁及商业条款。
