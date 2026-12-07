# AI Agent、规则引擎及评测

## 分层
规则/文本预处理→意图分类→结构化字段提取→SKU/业务对象候选匹配→可信上下文绑定→规则/权限验证→工具计划→工具执行/审核→基于真实结果模板回复。LLM 不直接写 DB，不负责金额算术或权限。普通闲聊静默；被动监听与 @ 主动指令独立配置；人工回复/自发消息防循环。

| Agent | 输入/输出 | 工具边界 |
|---|---|---|
| Router | 消息及必要上下文→意图、优先级 | 不写业务 |
| Catalog | 型号/图片/规格→SKU 候选 | search_sku、propose_alias（草稿） |
| SupplierQuote | 文字/图片/Excel→逐行报价草稿 | draft_supplier_quote、submit_review |
| Inquiry | 下游需求→询价、货源候选、销售报价 | search_valid_supply、create_rfq、calculate_quote（程序）、draft_quote |
| Order | 接受、数量、地址→草稿/变更 | draft_order、request_confirmation、draft_change |
| Finance | 凭证→流水匹配候选 | submit_proof、suggest_match；不核销/付款 |
| Logistics | 单号/发货内容→候选绑定、查询 | draft_shipment、get_tracking |
| Support | 售后意图、材料→工单 | create_case、get_own_order |
| Risk | 异常及冲突→冻结/审核建议 | raise_exception；禁止任意解冻 |
| Analytics | 授权指标查询→解释 | scoped_report，仅内部或自身数据 |

## 命令协议（示例）
模型仅输出 {action, object_refs, extracted_fields, evidence_refs, missing_fields, ambiguity}；服务端注入 actor、merchant、relationship、group、auth_context、idempotency_key、expected_version。Pydantic schema 严格验证，拒绝额外敏感身份字段。型号/金额/单位/税费等歧义显式列出，不编造。多消息以企业+群+业务编号/引用/对象关联，支持不同人共同完成同一交易。并行订单不按“最近一条”自动归属。

## 工具级别
Read/Draft 可按授权自动；Write/Commit/External 依据确定性校验、权限及配置；Financial/Admin 仅网页独立人类审核、银行授权。工具前后置条件、幂等、期限、取消、预算和返回结果审计。AI 回复中“已下单/到账/发货”只能依据已成功业务事实。自动化模式 L0人工、L1监听、L2辅助、L3半自动、L4规则、L5异常驱动；模式不得突破安全底线。

## 模型和知识
规则/正则/Excel 解析优先，轻量模型分类，OCR+多模态读图，复杂上下文按需高能力模型。统一模型接口适配 GPT/DeepSeek 等，结构化输出、超时、主备、预算、脱敏、调用日志。企业/联系人/产品/交易/客户偏好/任务上下文分层；实时价格库存财务从业务服务读取。向量检索先按权限过滤，不能跨企业检索私有上下文。

## 评测和发布
真实业务样本经授权脱敏，合成边界案例，人工真值。回放/影子环境绝对禁止真实发送、正式订单和付款。比较意图、字段、SKU 精确匹配、误操作、拒答、延迟、成本；跨企业泄露和重复付款测试必须全部通过。模型置信度仅辅助，不能作为单一自动执行依据。人工修正留原输出、修正原因及版本，审核后沉淀规则/别名。Prompt、模型、工具 schema、配置均版本化，分群灰度、可回退、熔断。真实指标先基线测量再设目标。
