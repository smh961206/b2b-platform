# 真实进度

日期：2026-12-07｜状态：P1 基础工程完成并通过当前自动化、PostgreSQL、容器化和真实浏览器验收。

P1 证明的是组织、权限、微信绑定/群基座、事务事件、Mock 协议与部署链路可运行；不代表真实 wxauto、银行、物流或完整交易闭环已实现。

## 1. 阶段证据

| 交付 | 状态 | 可复现证据 |
|---|---|---|
| 文档与范围审计 | 完成 | 根规范、README、requirements.json、全部 docs 已读取；P1_ENGINEERING_AUDIT 记录冲突与边界 |
| Monorepo | 完成 | pnpm workspace、三个 React Web、共享包、两个 Python 包、CI、锁文件 |
| SQLAlchemy/Alembic | 完成 | PostgreSQL 迁移 `e46c99f410aa`；28 张表；SQLite upgrade/downgrade；PostgreSQL partial unique index 校验 |
| 组织/关系/成员 | 完成 | 企业档案与单一供货/采购身份原子创建、自动关系编号、邀请注册、仅微信联系人、成员停用与旧会话撤销 |
| IAM | 完成 P1 范围 | Argon2、签名令牌 + 数据库会话、撤销、登录限流、角色权限、群/对象数据范围 |
| 微信基础 | Mock 完成 | 一次性绑定/解绑、群唯一活跃、证据登记、激活清单、成员映射、设备登记 |
| Agent 协议 | Mock 完成 | 心跳、批量消息、逐条 ACK、设备密钥、任务租约、UNKNOWN 不重试、v1 JSON Schema |
| 一致性 | 完成 | `Idempotency-Key` + 请求摘要、审计、Outbox、Inbox 去重、Worker |
| 三端 Web | 完成 | 登录、工作台、企业关系、成员/邀请、群/绑定/设备、任务/审计/Outbox；PC 与 390px H5 |
| Compose | 完成 | PostgreSQL 16、Redis 7、RabbitMQ 3.13、LocalStack S3 4.9.2、API、Worker、Nginx 三端 |

## 2. 实际运行结果

| 验证 | 命令/环境 | 结果 |
|---|---|---|
| 后端质量 | `ruff check app tests alembic` | 通过 |
| 后端测试 | `.venv/bin/pytest -q` | 13 passed |
| Agent 测试 | `ruff check` + `pytest` | 3 passed |
| 前端类型 | `pnpm typecheck` | 4 个 workspace 通过 |
| 前端单测 | `pnpm test` | 1 passed；三个应用无独立单测文件 |
| 三端构建 | `pnpm build` | Admin/Supplier/Customer 均成功 |
| 本地 Playwright | 三 Vite 服务 + SQLite API | 4 passed |
| Compose Playwright | `http://127.0.0.1:8080` | 4 passed |
| PostgreSQL API | TestClient + Postgres | health、登录、2 关系、2 群通过 |
| 迁移状态 | `alembic current` | `e46c99f410aa (head)` |
| Redis | set/get/delete | 通过 |
| RabbitMQ | 认证连接及 exchange declare | 通过 |
| S3 | put/get/delete 合成对象 | 通过 |
| 完整 Compose | API/Worker/Web/基础设施 | 全部健康；三端入口 HTTP 200；Worker 持续运行 |

浏览器 E2E 覆盖内部端完整导航、供应商隔离、采购商隔离、移动端底部导航。容器化 E2E 使用真实 PostgreSQL 数据和 Nginx 代理。

## 3. 修复记录

- 初始 Compose 的 MinIO 镜像标签不可拉取，Docker Hub 仓库无访问权限；改为固定 `localstack/localstack:4.9.2` 的 S3 兼容服务，并实际验证桶初始化。
- 对象存储初始化容器初次被镜像入口接管，随后改为显式 shell entrypoint；桶策略命令修正后 Exit 0。
- Nginx 缺少显式 `root` 导致三端入口内部重定向循环 500；补齐后 Admin/Supplier/Customer 均返回 200。
- 最终重构建后 Worker 因只导入 Outbox 模型、缺少全模型注册而退出；补全 `domain.models` 导入并以 PostgreSQL `--once` 及 Compose 持续运行验证。
- 移动端 Ant Menu 横向溢出折叠为省略号，改为可滚动自定义按钮导航，并通过 390px E2E。
- 测试发现 UUID 外键传入字符串和权限错误码不一致，已修复并由测试回归。
- Redis 连通脚本最初未启用响应解码，属测试脚本问题，应用 `redis_client()` 已使用 `decode_responses=True`。
- 用户验收发现新建企业后无法在关系弹窗选择：根因是企业列表只返回已有关系方。已改为内部管理员可查询所有已登记 PARTNER 企业，并标记已建立/待建立关系；企业简称、法定名称均强制必填，创建成功后不再自动进入关系流程。
- 用户进一步确认合作企业只能绑定一种身份且两步操作合并：改为 `POST /partner-relationships` 事务同时创建企业、关系、审计和建群任务；关系编号由后端生成 `SUP/CUS-YYYYMMDD-XXXXXX`，数据库增加当前 partner 部分唯一索引。
- 用户验收确认术语和页面结构：用户可见“开户”改为“群激活”；关系页移除全量企业标签区，仅显示历史未关联“待处理企业档案”，并新增带原因、审计和 Outbox 的归档清理接口。
- 用户确认历史档案已清理完成，关系页进一步删除“待处理企业档案”卡片和归档弹窗；后台归档接口、审计与 Outbox 保留供运维/API 使用。

## 4. 未完成与阻塞

- wxauto/wxautox4 Plus 真实包版本、微信客户端补丁、商业授权、WINDOWS 交互桌面日志和 W01–W21 逐项证据未归档；真实 Adapter 默认关闭。
- 群成员完整名册、稳定群/群友标识、撤回/退群可靠事件仍无生产契约；高风险操作继续人工核验。
- MFA、外部企业交接、完整建群/邀请实机流程和独立财务审批属于后续阶段；P1 未伪造。
- RabbitMQ 已运行并具备传输适配器，但 P1 Worker 以 PostgreSQL Outbox/Inbox 为事实一致性主链；高吞吐 broker 消费拓扑待容量验证。
- 银行、物流、AI、商品、报价、订单、财务与真实交易闭环未实现。

## 5. 结论

P1 当前可本地开发、可迁移 PostgreSQL、可容器启动、可由三端浏览器登录使用，权限反例、幂等、Outbox/Inbox 和 Mock 外部副作用隔离均有自动化证据。P2 真实微信能力仍须独立验收，不能以本次 Mock/E2E 结果替代。
