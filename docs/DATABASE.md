# 数据库逻辑模型（P0）

以下为领域表及关键字段/约束定义，不是完整可执行 DDL。P1 根据此模型生成 Alembic 迁移、外键、索引和测试。所有业务表 UUID PK，created_at/updated_at timestamptz；可变聚合加 version bigint；交易表带 merchant_org_id、relationship_id，权限查询禁止只按裸 ID。金额使用 NUMERIC(20,4) 或结算 NUMERIC(20,2)（币种精度需评审），单价 NUMERIC(20,6)，数量 NUMERIC(20,6)，禁止 float。统一货币/单位、税额及舍入快照。

## 1. 组织与权限
| 表 | 核心字段/约束 |
|---|---|
| organizations | id, name, legal_name, status, registration_ref（受控） |
| relationships | merchant_org_id, partner_org_id, direction SUPPLIER/CUSTOMER, status, code；当前关系 unique(merchant,partner,direction)；当前合作身份 partial unique(merchant,partner) |
| users | login_identifier unique, password_hash, status, auth_version |
| organization_members | org_id,user_id nullable（微信联系人可无登录）, name,status；有效成员去重 |
| roles, permissions, role_permissions | role_code、permission_code；权限组合唯一 |
| member_roles | member_id,role_id,scope,valid_from,to |
| staff_assignments | relationship_id, internal_member_id, duty, primary_flag, effective_range |
| addresses | relationship_id, recipient, phone_enc, detail_enc, verified_at |
| bank_accounts | owner_org_id, encrypted_account_no, holder, bank, version, approval_status |

## 2. 微信与消息
| 表 | 核心字段/约束 |
|---|---|
| wechat_identities | provider, stable_external_id nullable, display_name, evidence_level |
| wechat_bindings | identity_id,member_id,verified_at,status,verification_method；历史不覆盖 |
| wechat_groups | id, relationship_id, provider_group_ref nullable, display_name,status,verified_at；partial unique(relationship_id) where active |
| group_members | group_id,identity_id,member_id nullable, status, group_alias, joined_at,left_at |
| group_member_roles | group_member_id,permission_scope,validity |
| robot_accounts, agent_devices | robot identity, device public key, capabilities, versions,last_heartbeat,status |
| robot_group_assignments | group_id,robot_id,device_id,lease_token,expires_at,primary_flag；单活发送约束 |
| provisioning_tasks | relationship_id,group_id nullable,checklist,status,owner |
| messages | group_id,device_id,source_event_key,provider_id nullable,sender_identity,occurred_at,captured_at,received_at,kind,body,raw_ref,history_flag；unique(device_id,source_event_key) |
| message_mentions | message_id,target_identity_id,raw_token,verified |
| attachments | message_id,blob_id,filename,mime,size,sha256,scan_status,parse_status |
| sync_checkpoints, capture_gaps | device/group, checkpoint, gap_start/end, resolution |
| outbound_messages | group_id,source_task_id,template_version,payload,expires_at,idempotency_key,send_status,attempts,lease_token,result_evidence；unique key |
| group_policies | group_id,version,automation_mode,allowed_actions,limits |
| business_sessions | relationship_id,group_id,type,subject,linked_objects,state,expires_at |
| business_message_links | message_id, object_type,object_id,relation_type；unique tuple；领域层验证对象归属 |

## 3. 商品与询报价
| 表 | 核心字段/约束 |
|---|---|
| brands, categories, products | 商品分类及产品主资料 |
| product_skus | product_id,brand_id,model_norm,spec_key,quality_grade,base_unit,status；经审核业务键唯一 |
| sku_aliases | supplier_scope nullable,alias,sku_id,status,verified_by；歧义须审核 |
| unit_conversions | sku_id,unit,base_ratio,min_increment,split_allowed |
| supplier_products | relationship_id,sku_id,supply_scope,lead_time,quality,terms |
| supplier_quotes | supplier_product_id,version,unit_price,currency,unit,qty_min/max,stock_reported,tax_included,tax_rate,freight_terms,effective_from/to,source_message_id,status |
| quote_import_batches, quote_import_rows | file_id,source,mode,parsed_data,errors,review_status,publication_id |
| stock_commitments | supplier_product_id,qty,confirmed_by,source,valid_until,status |
| stock_reservations | commitment_id,sales_item_id,qty,status,expires_at |
| pricing_rules, customer_prices | scope,version,formula,limits,approval,effective_range |
| inquiries, inquiry_items | relationship_id,code,source,sku_id,raw_model,qty,state |
| supplier_rfq_tasks | inquiry_item_id,supplier_relationship_id,code,status,due_at |
| sales_quotes, sales_quote_items | inquiry_id,version,state,valid_until,sku_snapshot,qty,sale_price,cost_snapshot,terms,rule_version |
| sales_opportunities | relationship_id,sku_id,target_price,expected_qty,due_at,status |

## 4. 订单与采购
| 表 | 核心字段/约束 |
|---|---|
| trades | merchant_org_id,trace_no unique,customer_relationship_id,created_by |
| sales_orders | trade_id,relationship_id,order_no,accepted_quote_version,order_status,currency,total,recipient_snapshot,source,confirmed_at |
| sales_order_items | sales_order_id,sku_snapshot,ordered_qty,cancelled_qty,unit_price,tax,freight,version |
| purchase_orders | supplier_relationship_id,order_no,status,currency,total,confirmed_at |
| purchase_order_items | purchase_order_id,sku_snapshot,ordered_qty,cancelled_qty,unit_cost,tax,terms |
| order_item_allocations | sales_item_id,purchase_item_id,allocated_qty,active；unique active pair/lot |
| order_changes | order_type,order_id,base_version,proposed_delta,approval,state |
| delivery_plans | order_item_id,due_date,qty,state |
| inventory_lots, inventory_movements | 扩展：多采购形成实际自有库存及成本，不用外部报告库存代替 |

## 5. 财务
| 表 | 核心字段/约束 |
|---|---|
| receivables, payables | order_id,currency,amount,due_at,adjustment_ref,state |
| payment_proofs | relationship_id,attachment_id,claimed_amount,payer,claimed_ref,review_state |
| bank_transactions | bank_account_id,provider_transaction_id nullable,amount_signed,currency,booked_at,external_ref,raw_evidence,identity_quality；稳定流水号唯一，弱标识进入核实 |
| payment_allocations | bank_transaction_id,obligation_type/id,amount,allocation_state,reversal_of nullable |
| payout_requests | payable_id,beneficiary_account_version,amount,currency,request_version,approval_digest,state,external_ref |
| fund_reservations | payout_request_id,amount,state,expiry |
| approval_tasks | subject_type/id,subject_version,digest,approver_member_id,decision,time |
| refunds | sales/purchase reference,amount,reason,approval_id,state,transaction_id |
| expenses, cost_allocations | source,amount,currency,allocation_basis,sales_item_id,allocated_amount |
| invoices, invoice_items | order links,amount,tax,issuer,recipient,state,document_ref |
| accounting_periods, ledger_entries | period,state,source_ref,debit/credit or signed entry,correction_of,posted_at |

## 6. 履约及售后
| 表 | 核心字段/约束 |
|---|---|
| shipments | supplier_relationship_id,carrier,tracking_no,recipient_snapshot,status,direction,source |
| shipment_items | shipment_id,allocation_id,quantity,active；数量不超有效分配 |
| tracking_events | shipment_id,provider_event_key,occurred_at,status,description；去重 |
| delivery_confirmations | shipment_id,confirmed_by,quantity,evidence |
| after_sales | customer_relationship_id,sales_order_id,reason,status,responsibility,owner |
| return_items | after_sale_id,sales_item_id,quantity,condition,refund_ref |

## 7. 工作流、AI、运营
| 表 | 核心字段/约束 |
|---|---|
| tasks, task_attempts | type,subject,assignee,status,deadline,lease,attempt,error,priority |
| exceptions | subject,category,severity,owner,sla,state,resolution |
| outbox_events, inbox_events | event_id,aggregate_id,version,type,payload,status；消费方+event_id 唯一 |
| agent_runs, extraction_results, agent_tool_calls | model/prompt/rule version,source,evidence,structured_output,review,tool_result,cost |
| audit_logs | actor,scope,action,subject,before/after redacted,trace_id,time；追加写 |
| config_versions, feature_flags | scope,key,value,version,review_state |
| evaluation_cases, evaluation_runs | 合成/脱敏输入、期望、结果、版本 |

## 8. 事务约束与索引
- 金额、数量非负（冲销流水显式 signed）；数量及核销跨行合计不能仅用 CHECK，锁定父聚合后检查并写入；所有路径遵循同一锁顺序。并发测试验证不超额。
- 唯一业务号按经营主体及类型；客户端幂等键按主体+命令+key 唯一，存请求摘要，复用不同参数返回冲突。
- 常用联合索引：relationship_id+status+created_at，group_id+occurred_at，sku_id+有效期，bank_account_id+booked_at，shipment_id+occurred_at，tasks(status,due_at,priority)，outbox(status,created_at)。
- 先实现应用层行级权限并用数据库约束、独立测试强化；评估 RLS，启用后必须用非 owner 角色并验证连接池上下文。日志/消息按量测分区，分区唯一键设计须明确。
- 成交快照、财务分录、原始事件不可普通更新删除；更正以版本/反向记录完成。软删除不替代法定/必要数据清理。完整外键、迁移及物理 schema 属 P1 任务。

## P1 物理迁移快照

首版迁移：`services/backend/alembic/versions/e46c99f410aa_initialize_p1_organization_iam_wechat_.py`。
单一合作身份迁移：`services/backend/alembic/versions/f91a7c2d4e10_one_current_identity_per_partner.py`。

已创建 28 张表，覆盖：

- 组织关系：`organizations`、`relationships`、`staff_assignments`。
- IAM：`users`、`auth_sessions`、`roles`、`permissions`、`role_permissions`、`organization_members`、`member_roles`、`member_invitations`。
- 微信：`wechat_identities`、`wechat_bindings`、`wechat_groups`、`group_members`、`robot_accounts`、`agent_devices`、`robot_group_assignments`、`group_policies`、`messages`、`attachments`。
- 工作流：`audit_logs`、`outbox_events`、`inbox_events`、`idempotency_records`、`tasks`、`agent_tasks`。

关键约束已实际在 PostgreSQL 验证：

- `uq_relationship_scope_direction`：经营主体 + 合作方 + 方向唯一。
- `uq_current_relationship_partner`：经营主体 + 合作方当前状态部分唯一，禁止同一企业绑定第二种身份。
- `uq_active_group_relationship`：同一关系仅一个 `ACTIVE` 群，PostgreSQL/SQLite partial unique index。
- `uq_active_identity_binding`：同一微信身份仅一个 `ACTIVE` 绑定。
- `uq_idempotency`：用户 + 命令 + key 唯一；请求摘要由应用层比较。
- `uq_inbox_consumer_event`：消费方 + event_id 唯一。
- `uq_message_device_event`：设备 + source_event_key 唯一。

升级/降级均在 SQLite 完成演练；PostgreSQL 已执行 `upgrade head` 并验证迁移版本和索引。回退策略：发布前先在隔离数据库执行 `downgrade base`，生产收缩迁移需先备份并确认无新版本写入；不得在含真实业务数据的环境直接演练 destructive downgrade。
