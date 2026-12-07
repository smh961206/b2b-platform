# 技术栈与依赖基线

| 层 | 建议 | 初期启用 |
|---|---|---|
| Web | React + TypeScript + Vite；Ant Design PC、Ant Design Mobile H5；TanStack Query | 是 |
| API | FastAPI、Pydantic、SQLAlchemy、Alembic | 是 |
| 业务数据库 | PostgreSQL；Decimal 数值、UTC | 是 |
| 设备端 | Python 3.12（建议）、wxautox4 Plus 适配器、SQLite、PySide6 可选界面 | 是，先命令行/托盘最小功能 |
| 缓存 | Redis | 按实际限流/缓存需要 |
| 队列 | PostgreSQL Outbox + Worker；Celery/RabbitMQ 按吞吐需要接入 | 先简单可靠 |
| 文件 | S3 兼容存储；本地开发模拟 | 是 |
| AI | 统一模型接口（GPT/DeepSeek/其他），规则优先；复杂工作流按需 LangGraph | 分阶段 |
| 解析 | openpyxl（禁宏/外部链接）、OCR、多模态；PDF 解析按需 | 分阶段 |
| 运维 | Docker Compose、Nginx、CI、结构化日志、OpenTelemetry、Prometheus/Grafana 按需 | 最小启动后扩展 |

不宣称具体依赖最新版本或兼容性；初始化时根据目标系统、Python/Node 运行时、wxauto 已实测版本锁定依赖，建立 lockfile、软件物料清单和许可证审查。禁止默认公网暴露 PostgreSQL/Redis。使用 OpenAPI 生成共享 TS SDK；设备协议使用 JSON Schema 版本。部署环境与真实银行/物流接口待选。wxauto v4 接口及免费/Plus 差异见 [能力矩阵](WECHAT_CAPABILITIES.md)，实际包版本及微信补丁版本尚未锁定。

## P1 已锁定基线

运行时：Python 3.12+（当前 3.12/3.13 验证）、Node.js 22、pnpm 10.28.2、uv 0.9.27。
后端：FastAPI 0.165.2、SQLAlchemy 2.1.10、Alembic 1.20.1、Pydantic 2.14.4、psycopg 3.3.9。
前端：React 19.3.1、Ant Design 6.7.3、TanStack Query 5.108.6、Vite 8.4.1、TypeScript 5.9.3。
测试：pytest 8.4.2、Vitest 5.1.2、Playwright 1.65.2。

完整锁文件为 `services/backend/uv.lock`、`apps/desktop-agent/uv.lock` 和 `pnpm-lock.yaml`。直接依赖原因、版本及许可证登记见 [DEPENDENCY_REVIEW](DEPENDENCY_REVIEW.md)。
