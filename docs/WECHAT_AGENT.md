# wxauto 本地监控程序专项设计

## 1. 能力证据与接入边界
用户文字确认：wxauto 已实测单聊、群聊监听与自动回复；此项目实际业务均为专属群。用户随后确认前述 wxauto 能力均支持，作为开发能力基线；尚无各项独立日志，不作为生产验收。仓库 https://github.com/cluic/wxauto ；官方 v4.0 接口已核对，详见 [能力矩阵](WECHAT_CAPABILITIES.md)。建议 wxautox4 Plus、Python 3.12、Windows 11，实际版本组合与授权待核实。

验证清单：多群并发、发送者识别、@解析、成员列表、建群、邀请、图片、Excel、引用、历史补采、去重、断网重启、长期运行、云端任务、商业授权。每项保存版本、日期、环境、输入、输出、失败和截图/日志（脱敏）。商业授权与平台使用条件分别审查。自动建群/成员变动不能稳定支持时，采用人工建群、人工核验及定期检查。

## 2. 结构与接口
```text
desktop-agent/
  adapters/{base,wxauto,mock}
  collectors/{listener,attachments,group_registry}
  storage/{sqlite,blob_cache,checkpoints}
  transport/{sync,task_client,heartbeat}
  execution/{send_queue,leases,result_verifier}
  runtime/{watchdog,health,config}
  ui/ tests/
```
Adapter 契约：list_visible_groups、resolve_group、listen、read_recent、download_attachment、send_text、send_file、mention、health；create_group/invite/list_members 为 capability-gated 可选能力。输出外部稳定标识（如果可用）、显示名、原始事件、时间及 evidence_level，不把昵称伪装成唯一 ID。测试实现 mock adapter，业务后端不依赖微信库。

## 3. 绑定及消息采集
建企业→生成专属群建群任务→拉入外部多人/我方业务财务多人/机器人→选择实际群→管理员核验群身份→成员绑定（一次性验证码+后台核验）→收发测试→启用。优先使用经批准的 CreateGroup、AddGroupMembers、SetGroupName/Remark；每一步核验实际结果，未知结果禁止盲重试。完整成员名单及稳定身份未获文档保证，保留人工名册与网页登录验证。单群主发送者；群名重复、变更、人员重名/退群时重新验证。内部人员可跨群分配，外部身份未绑定时只做非敏感咨询。任何群敏感输出以群所有可见受众校验。

采集只针对允许群。新消息先在 SQLite 持久化 event UUID 与本地序号，再批量上传；云端 ACK 已提交后推进 checkpoint。优先使用真实稳定 ID；缺失时使用内容/发送者/时间/相邻序列的复合指纹做候选匹配，不能把完全相同的真实重复消息错误删除。附件独立下载、扫描、hash、上传、确认；失败不丢主消息，生成补传任务。历史消息带 history_flag，禁止直接触发外部执行。群级 capture_gap 标记无法确认的缺失时段。

## 4. 发送队列
云端签发带 task_id、group_id、绑定版本、payload、expires_at、lease_token 的任务。客户端验证设备身份及群，串行执行桌面操作；发送前云端重验规则、有效期、授权、人工接管。按交易依赖+优先级调度。记录 QUEUED/LEASED/SENDING/SENT_VERIFIED/UNKNOWN 等，发送后用可得证据核实；不确定结果不得盲重发。人工发送及机器人自发消息只记录，防循环。多设备采用短租约、fencing token 及实际设备停止确认；旧设备离线不能继续发新消息。

## 5. 本地界面与运维
托盘状态/连接、群列表、待下载附件、同步积压、发送任务、人工暂停、异常恢复。Windows 交互会话、锁屏、RDP 断开、微信更新/登录、网络故障需专项测试。云端远程下发版本化配置，不分发数据库/银行高权密钥。设备认证、密钥撤销、磁盘加密、脱敏日志、缓存限额及清理。离线网页业务独立运行。

## 6. 试验与验收
先用两个合成业务群及测试账号，验证并发、重名、同内容连续消息、重复文件、断网后补采、重启发送不确定、历史回放、错误目标群拒绝。再用已授权业务群观察模式试点。报告真实覆盖率、采集/发送延迟、设备容量、缺口、CPU/内存，不猜测最大群数。任何未验证能力必须禁用或人工回退。

## P1 实施结果

- Agent 包：`apps/desktop-agent`；统一 Adapter 契约含群发现、解析、发送、健康；能力矩阵记录 documented/user_reported/tested/enabled。
- Mock Adapter 全部合成能力已启用，但只在内存记录发送，不连接微信。
- wxautox4 Plus Adapter 惰性导入 SDK；默认关闭，所有方法先通过环境与能力门禁，真实发送未实现。
- 通信协议：`packages/protocols/agent-v1.schema.json`；心跳、100 条内消息批量、task claim/result。
- 设备认证：`X-Device-Key`，服务端只保存 SHA-256；设备只能访问已分配群。
- 入站：event_id 在设备范围唯一，Inbox 同时去重；已提交后才返回 accepted。
- 出站：群必须 ACTIVE、设备必须在线、任务有有效期/租约；UNKNOWN 不回队，明确 `retry_safe=false`。
- 微信身份：一次性 6 位码、10 分钟有效、哈希存储；支持本人或授权管理员给“仅微信联系人”发起；解绑保留历史并移除群成员当前映射。

尚未取得真实微信版本、授权和授权测试群日志，因此不声明任何 W01–W21 生产可用。
