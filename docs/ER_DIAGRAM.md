# 核心 ER 图
```mermaid
erDiagram
 ORGANIZATIONS ||--o{ RELATIONSHIPS : merchant
 ORGANIZATIONS ||--o{ ORGANIZATION_MEMBERS : contains
 USERS o|--o{ ORGANIZATION_MEMBERS : login
 ORGANIZATION_MEMBERS ||--o{ WECHAT_BINDINGS : verifies
 WECHAT_IDENTITIES ||--o{ WECHAT_BINDINGS : identity
 RELATIONSHIPS ||--o{ WECHAT_GROUPS : historical_groups
 WECHAT_GROUPS ||--o{ GROUP_MEMBERS : contains
 WECHAT_IDENTITIES ||--o{ GROUP_MEMBERS : participates
 WECHAT_GROUPS ||--o{ MESSAGES : receives
 MESSAGES ||--o{ ATTACHMENTS : contains
 MESSAGES ||--o{ BUSINESS_MESSAGE_LINKS : evidence
 RELATIONSHIPS ||--o{ SUPPLIER_PRODUCTS : supplies
 PRODUCT_SKUS ||--o{ SUPPLIER_PRODUCTS : matches
 SUPPLIER_PRODUCTS ||--o{ SUPPLIER_QUOTES : prices
 RELATIONSHIPS ||--o{ INQUIRIES : asks
 INQUIRIES ||--o{ INQUIRY_ITEMS : lines
 INQUIRY_ITEMS ||--o{ SUPPLIER_RFQ_TASKS : fanout
 INQUIRIES ||--o{ SALES_QUOTES : versions
 SALES_QUOTES ||--o{ SALES_QUOTE_ITEMS : lines
 TRADES ||--o{ SALES_ORDERS : traces
 SALES_ORDERS ||--o{ SALES_ORDER_ITEMS : lines
 PURCHASE_ORDERS ||--o{ PURCHASE_ORDER_ITEMS : lines
 SALES_ORDER_ITEMS ||--o{ ORDER_ITEM_ALLOCATIONS : allocated
 PURCHASE_ORDER_ITEMS ||--o{ ORDER_ITEM_ALLOCATIONS : fulfills
 ORDER_ITEM_ALLOCATIONS ||--o{ SHIPMENT_ITEMS : ships
 SHIPMENTS ||--o{ SHIPMENT_ITEMS : contains
 SHIPMENTS ||--o{ TRACKING_EVENTS : tracks
 SALES_ORDERS ||--o{ RECEIVABLES : owes
 PURCHASE_ORDERS ||--o{ PAYABLES : owes
 BANK_TRANSACTIONS ||--o{ PAYMENT_ALLOCATIONS : allocates
 SALES_ORDERS ||--o{ AFTER_SALES : supports
 AFTER_SALES ||--o{ RETURN_ITEMS : returns
```
图仅表达主链。供应商/采购商是 relationships.direction 两种取值，但同一经营主体下每个合作企业当前只能选择一种；一个交易可关联多个 PO，一个 PO 可服务多个 SO，连接由行级分配完成。应收应付与银行流水的多对多由核销表表达（多态外键可替换为两个强类型分配表）；消息、任务、审计对象关联需按领域做归属验证。物理外键在迁移阶段完善。
