# AI B2B 供应链智能交易平台 · P0 设计基线

版本：0.1.2（2026-12-07）｜状态：设计草案，待业务确认；无生产代码。

## 目标
面向赚取购销差价的自营交易主体，打通上游供应商专属微信群、下游采购商专属微信群、内部业务/财务/支持工作台及上下游 PC/H5 门户。统一商品、询报价、销售/采购、收付款、物流和经营数据；AI 负责提取与协同，确定性领域服务决定交易行为。

## 阅读顺序
1. [产品需求 PRD](docs/PRD.md)、[需求登记册](docs/REQUIREMENTS.md)及[业务规则](docs/BUSINESS_RULES.md)
2. [架构](docs/ARCHITECTURE.md)、[技术栈](docs/TECH_STACK.md)、[数据模型](docs/DATABASE.md)、[ER 图](docs/ER_DIAGRAM.md)
3. [权限](docs/PERMISSIONS.md)、[工作流](docs/WORKFLOW.md)、[财务](docs/FINANCE.md)、[物流](docs/LOGISTICS.md)
4. [微信接入](docs/WECHAT_AGENT.md)、[wxauto 能力矩阵](docs/WECHAT_CAPABILITIES.md)、[AI](docs/AI_AGENT.md)、[API](docs/API.md)、[事件](docs/EVENTS.md)
5. [页面](docs/PAGES.md)、[UI/UX](docs/UI_UX.md)、[安全](docs/SECURITY.md)、[测试](docs/TESTING.md)、[部署](docs/DEPLOYMENT.md)
6. [路线图](docs/ROADMAP.md)、[任务](docs/TASKS.md)、[进度](docs/PROGRESS.md)、[决策登记](docs/DECISIONS.md)

根目录 AGENTS.md 是后续 AI 编程约束；requirements.json 是机器可读需求索引。所有路径均相对仓库根目录。

## 当前交付边界
此包为 P0 设计基线，不包含可运行 Web、SQL migration、银行/物流签约或已验证 wxauto 测试报告。用户进一步确认前述 wxauto 能力均支持；记录为用户确认，不等于本项目生产验收。具体运行版本、实测日志及商业授权凭据待归档。已核对 v4.0 官方接口，建议 Plus wxautox4；建群、邀请、文件下载、历史补采等有文档依据。商业授权、实际身份稳定性、并发和离线完整性需独立验收。

## 下一步
按 TASKS 的 T001–T005 初始化仓库并建立本地开发环境；先实现组织权限和微信接入契约，后续以一笔模拟订单走通全部链路。禁止在测试环境向真实群发消息或调用真实付款。
