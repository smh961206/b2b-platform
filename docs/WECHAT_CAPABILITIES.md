# wxauto 官方接口能力与实施矩阵

核对日期：2026-12-07。依据用户提供的 v4.0 安装文档及其链接的类文档。此处为业务相关接口核对，不是全部 SDK 方法清单。状态 D=官方文档列出，U=用户报告基本功能实测（版本未注明），V=需本项目实机验收，N=本次未找到明确接口保证。D 不等于生产可用。

## 用户确认补充（2026-12-07）
用户回复“都支持”，确认此前列出的 wxauto 功能能力可作为开发基线。矩阵保留逐项官方文档证据及项目验收要求；此确认不替代逐项实机记录，也不推断稳定唯一 ID、无漏采、商业授权已购买或具体许可范围。P1 无需等待这些生产验收。

## 版本基线
- 建议 Windows 11 + Python 3.12 + 微信 4.1 系列 + wxautox4 Plus；实际客户端及包版本以实测兼容组合锁定。
- 免费版 wxauto4 支持 Python 3.9–3.12，安装页列出的客户端支持上限为 4.1.8.107；Plus 支持 Python 3.9–3.13。安装页未给出 Plus 全部客户端补丁的兼容矩阵。
- 3.9 版本作为独立可选适配器，不混用 4.x 方法签名。Plus 需在正式获授权设备激活，不在沙箱激活。

## 接口与业务映射
| ID | 能力 | v4 接口 | 版本 | 证据 | 业务用途/限制 |
|---|---|---|---|---|---|
| W01 | 会话发现 | GetSession, ChatWith, ChatInfo | 基础 | D/V | 群名、类型、人数；不能当稳定群 ID |
| W02 | 最近群列表 | GetAllRecentGroups | Plus | D/V | 发现候选群，不是完整群目录 |
| W03 | 监听 | AddListenChat(nickname, callback), RemoveListenChat, StartListening, StopListening, KeepRunning | Plus | D/U/V | 单群及多群消息接入；回调只采集，避免阻塞 |
| W04 | 读取消息 | GetAllMessage, GetNextNewMessage | 后者 Plus | D/V | 可见窗口及新消息；覆盖率须实测 |
| W05 | 历史补采 | GetHistoryMessage(n, callback, interval, speed, goback) | Plus | D/V | 有界补采；不可保证全量历史；历史数据不触发交易 |
| W06 | 发送文本及@ | SendMsg(msg, who, clear, at, exact) | 基础 | D/U/V | 低频授权业务回复；真实@目标与重名行为实测 |
| W07 | 文件发送 | SendFiles(filepath, who, exact) | 基础 | D/V | 发送经批准的报价单/订单文件 |
| W08 | 引用回复 | HumanMessage.quote(text, at, timeout) | 文档未标Plus | D/V | 引用订单上下文；原消息失效时降级 |
| W09 | 创建群 | CreateGroup(contacts) | Plus | D/V | 人工批准的已知业务联系人建群；结果不等于稳定群 ID |
| W10 | 邀请成员 | ChatWith 后 AddGroupMembers(members) | Plus | D/V | 定向邀请已授权联系人；4.x 不沿用3.9 group 参数 |
| W11 | 群设置 | SetGroupName, SetGroupRemark, SetGroupAnnouncement, SetGroupMyNickname | Plus | D/V | 标准群名称、业务标识、群内告知；实际权限须核查 |
| W12 | 发送者资料 | sender, FriendMessage.sender_info(), GetFriendDetails | 后者 Plus | D/V | 资料辅助核验；不保证每个群友都有稳定微信号 |
| W13 | 消息身份 | id, attr, type, info, content, hash | hash Plus | D/V | UI ID 会变化，hash 可能重复；复合指纹与序列核对 |
| W14 | 引用内容 | QuoteMessage.quote_content, quote_nickname, download_quote_image | 下载引用图 Plus | D/V | 订单关联候选，不保证原始消息唯一 ID |
| W15 | 图片 | ImageMessage.download(original), ocr | 文档未标Plus | D/V | 价格图/付款凭证；到账另由银行核实 |
| W16 | 文件下载 | FileMessage.download(dir_path, force_click, timeout) | Plus | D/V | Excel/PDF；禁止默认 force_click，隔离扫描后解析 |
| W17 | 视频/语音 | VideoMessage.download, VoiceMessage.to_text | 文档未标Plus | D/V | 可选售后资料；语音识别结果仍需业务校验 |
| W18 | 特殊消息 | LocationMessage, LinkMessage.get_url, MergeMessage, NoteMessage.get_content/save_files/to_markdown | Plus | D/V | 类型识别不等于结构完整；合并转发内部明细和定位坐标不作保证 |
| W19 | 在线与本机身份 | IsOnline, GetMyInfo | Plus | D/V | 设备健康与机器人绑定；在线不等于无漏采 |
| W20 | 时间标记 | TimeMessage.time | 版本相关 | D/V | 保留时间证据及精度，不虚构每条消息精确时间 |
| W21 | 完整成员名单、稳定群ID/群友ID、入站@结构、撤回/退群可靠事件 | 未见明确契约 | 未定 | N/V | 人工核验及网页二次确认；无法判定时禁止敏感操作 |

GetHistoryMessage 的 CALLBACK_STOP_SIGN 文档标注从 v40.1.8 支持，TimeMessage 从 v40.1.9 支持；按锁定版本测试。发送语音 SendAudio 为 Beta，依赖微信 4.1.9+ 及额外配置，不纳入首期。朋友圈、陌生人添加、批量营销、账号群控等不进入本项目能力范围。

## 群激活执行契约
管理员创建合作关系→生成企业专属群建群任务→审核已授权联系人清单→CreateGroup→核验实际群→SetGroupName/SetGroupRemark→按需 AddGroupMembers→人工确认实际成员、群内告知与身份绑定→启用监听→测试回复→激活。每一步独立记录结果与证据。建群或邀请结果不确定时不得盲目重试；核对实际群，无法核对则人工接管。机器人已是建群发起者时不重复邀请自身。只有群名不足以识别目标，重名或不确定时暂停发送。完整成员名册由后台审核维护，成员数量和已观察到的发言者只作为核对信号。

## 适配器实施
首期 `MockAdapter` 与 `Wxautox4Adapter` 共用能力声明；每个能力分别记录 documented/user_reported/tested/enabled。运行时探测仅证明方法存在，不能代替实测。所有 UI 操作统一串行调度；监听回调与发送队列隔离，附件下载在消息对象有效期内受控进行。子窗口发送忽略 who/exact 参数，必须验证绑定的 Chat 对象与窗口实际信息；主窗口操作使用精确匹配并再次核对。历史补采、重启、模糊重复消息进入专门核验逻辑。

## 验收和授权
AT04 扩展为 W01–W21 子检查，每项记录包版本、微信版本、系统、输入、输出、脱敏日志及人工回退。额外测试重名、改名、离线补采、重复文本、@同名用户、建群结果不确定。授权范围与实际使用场景需向项目方确认；Plus 商业授权不等于微信平台授权。仅处理经授权且必要的业务会话，遵守适用政策；不规避限制。未取得证据的能力默认不对生产开启。

## 官方资料
- https://docs.wxauto.org/docs/install.html
- https://docs.wxauto.org/docs/class/WeChat.html
- https://docs.wxauto.org/docs/class/Chat.html
- https://docs.wxauto.org/docs/class/Message.html
- https://docs.wxauto.org/docs/class/Other.html
- https://docs.wxauto.org/legal/commercial-license.html
- https://docs.wxauto.org/legal/acceptable-use.html
