import {
  ApiOutlined,
  CheckCircleOutlined,
  DesktopOutlined,
  LinkOutlined,
  PlusOutlined,
  SafetyCertificateOutlined,
  WechatOutlined,
} from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Alert,
  App,
  Button,
  Card,
  Col,
  Descriptions,
  Form,
  Input,
  Modal,
  Row,
  Select,
  Space,
  Statistic,
  Tag,
  Typography,
} from "antd";
import { useState } from "react";

import { QueryBoundary, statusColor } from "../components/DataState";
import { api, ApiError, idempotencyKey } from "../lib/api";
import { useSession } from "../session";
import type { Relationship, VerifiedIdentity, WeChatGroup } from "../types";

interface GroupForm {
  relationship_id: string;
  display_name: string;
  provider_group_ref?: string;
}

interface BindingForm {
  display_name: string;
  stable_external_id?: string;
}

interface ChallengeResult {
  binding_id: string;
  identity_id: string;
  challenge_code: string;
  expires_at: string;
  warning: string;
}

interface DeviceResult {
  device_id: string;
  name: string;
  device_key: string;
  warning: string;
}

interface EvidenceForm {
  provider_group_ref: string;
  display_name?: string;
}

interface GroupMemberForm {
  identity_id: string;
}

export function WechatPage() {
  const session = useSession();
  const { message } = App.useApp();
  const queryClient = useQueryClient();
  const [groupOpen, setGroupOpen] = useState(false);
  const [bindingOpen, setBindingOpen] = useState(false);
  const [challenge, setChallenge] = useState<ChallengeResult | null>(null);
  const [verificationCode, setVerificationCode] = useState("");
  const [deviceResult, setDeviceResult] = useState<DeviceResult | null>(null);
  const [evidenceGroup, setEvidenceGroup] = useState<WeChatGroup | null>(null);
  const [memberMapGroup, setMemberMapGroup] = useState<WeChatGroup | null>(
    null,
  );
  const [activationError, setActivationError] = useState<string | null>(null);
  const [activationDetails, setActivationDetails] = useState<string[]>([]);
  const [groupForm] = Form.useForm<GroupForm>();
  const [bindingForm] = Form.useForm<BindingForm>();
  const [evidenceForm] = Form.useForm<EvidenceForm>();
  const [memberMapForm] = Form.useForm<GroupMemberForm>();
  const canManage = session.hasPermission("wechat.manage");
  const canBind = session.hasPermission("wechat.bind");

  const groupsQuery = useQuery({
    queryKey: ["wechat-groups", session.membershipId],
    queryFn: () =>
      api.get<WeChatGroup[]>("/wechat/groups", {
        membershipId: session.membershipId,
      }),
  });
  const relationshipsQuery = useQuery({
    queryKey: ["relationships", session.membershipId],
    queryFn: () =>
      api.get<Relationship[]>("/relationships", {
        membershipId: session.membershipId,
      }),
  });
  const identitiesQuery = useQuery({
    queryKey: ["verified-identities", session.membershipId],
    queryFn: () =>
      api.get<VerifiedIdentity[]>("/wechat/identities", {
        membershipId: session.membershipId,
      }),
    enabled: canManage,
  });

  const createGroup = useMutation({
    mutationFn: (values: GroupForm) =>
      api.post<WeChatGroup>(
        "/wechat/groups",
        values,
        idempotencyKey("wechat-group"),
        session.membershipId,
      ),
    onSuccess: () => {
      message.success("群记录与开户任务已创建");
      setGroupOpen(false);
      groupForm.resetFields();
      void queryClient.invalidateQueries({ queryKey: ["wechat-groups"] });
    },
    onError: (error) =>
      message.error(
        error instanceof ApiError ? error.message : "创建群记录失败",
      ),
  });

  const bindingChallenge = useMutation({
    mutationFn: (values: BindingForm) =>
      api.post<ChallengeResult>(
        "/wechat/bindings/challenge",
        values,
        idempotencyKey("wechat-binding"),
        session.membershipId,
      ),
    onSuccess: (data) => {
      setChallenge(data);
      setVerificationCode("");
    },
    onError: (error) =>
      message.error(
        error instanceof ApiError ? error.message : "生成验证码失败",
      ),
  });

  const verifyBinding = useMutation({
    mutationFn: () =>
      api.post<{ binding_id: string; status: string; verified_at: string }>(
        `/wechat/bindings/${challenge?.binding_id}/verify`,
        { challenge_code: verificationCode },
        idempotencyKey("wechat-verify"),
        session.membershipId,
      ),
    onSuccess: () => {
      message.success("微信身份已完成一次性验证");
      setBindingOpen(false);
      setChallenge(null);
      bindingForm.resetFields();
    },
    onError: (error) =>
      message.error(
        error instanceof ApiError ? error.message : "验证码验证失败",
      ),
  });

  const activateGroup = useMutation({
    mutationFn: (group: WeChatGroup) =>
      api.postWithHeaders<WeChatGroup>(
        `/wechat/groups/${group.id}/activate`,
        {},
        { "If-Match-Version": String(group.version) },
        idempotencyKey("wechat-activate"),
        session.membershipId,
      ),
    onSuccess: () => {
      setActivationError(null);
      setActivationDetails([]);
      message.success("开户清单通过，企业专属群已激活");
      void queryClient.invalidateQueries({ queryKey: ["wechat-groups"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (error) => {
      if (error instanceof ApiError) {
        setActivationError(error.message);
        setActivationDetails(
          Array.isArray(error.details) ? error.details.map(String) : [],
        );
      } else {
        setActivationError("激活检查失败");
        setActivationDetails([]);
      }
    },
  });

  const registerDevice = useMutation({
    mutationFn: (group: WeChatGroup) =>
      api.post<DeviceResult>(
        "/wechat/devices",
        {
          name: `Mock Agent · ${group.display_name.slice(0, 20)}`,
          software_version: "0.1.0",
          wechat_version: "mock",
          capabilities: { mock: true, send_text: true, send_file: true },
          group_id: group.id,
        },
        idempotencyKey("wechat-device"),
        session.membershipId,
      ),
    onSuccess: (data) => {
      setDeviceResult(data);
      void queryClient.invalidateQueries({ queryKey: ["wechat-groups"] });
    },
    onError: (error) =>
      message.error(error instanceof ApiError ? error.message : "登记设备失败"),
  });

  const updateEvidence = useMutation({
    mutationFn: ({
      group,
      values,
    }: {
      group: WeChatGroup;
      values: EvidenceForm;
    }) =>
      api.patch<WeChatGroup>(
        `/wechat/groups/${group.id}/evidence`,
        {
          ...values,
          expected_version: group.version,
        },
        idempotencyKey("wechat-evidence"),
        session.membershipId,
      ),
    onSuccess: () => {
      message.success("实际群证据已登记，进入成员与设备核验阶段");
      setEvidenceGroup(null);
      evidenceForm.resetFields();
      void queryClient.invalidateQueries({ queryKey: ["wechat-groups"] });
    },
    onError: (error) =>
      message.error(
        error instanceof ApiError ? error.message : "登记群证据失败",
      ),
  });

  const mapGroupMember = useMutation({
    mutationFn: ({
      group,
      identity,
    }: {
      group: WeChatGroup;
      identity: VerifiedIdentity;
    }) =>
      api.post(
        `/wechat/groups/${group.id}/members`,
        {
          identity_id: identity.identity_id,
          member_id: identity.member_id,
        },
        idempotencyKey("wechat-group-member"),
        session.membershipId,
      ),
    onSuccess: () => {
      message.success("已验证微信身份和系统成员已完成群映射");
      setMemberMapGroup(null);
      memberMapForm.resetFields();
      void queryClient.invalidateQueries({ queryKey: ["wechat-groups"] });
    },
    onError: (error) =>
      message.error(
        error instanceof ApiError ? error.message : "群成员映射失败",
      ),
  });

  return (
    <Space direction="vertical" size={20} style={{ width: "100%" }}>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          gap: 16,
          flexWrap: "wrap",
        }}
      >
        <div>
          <Typography.Title level={2} style={{ margin: 0 }}>
            微信身份与专属群
          </Typography.Title>
          <Typography.Text type="secondary">
            每个合作关系最多一个有效群；显示名、群名和昵称都不直接构成授权。
          </Typography.Text>
        </div>
        <Space wrap>
          {canBind ? (
            <Button
              icon={<LinkOutlined />}
              onClick={() => setBindingOpen(true)}
            >
              绑定我的微信身份
            </Button>
          ) : null}
          {canManage ? (
            <Button
              type="primary"
              icon={<PlusOutlined />}
              onClick={() => setGroupOpen(true)}
            >
              创建群记录
            </Button>
          ) : null}
        </Space>
      </div>

      {activationError ? (
        <Alert
          type="error"
          showIcon
          closable
          message={activationError}
          description={
            activationDetails.length ? (
              <ul style={{ margin: 0, paddingInlineStart: 20 }}>
                {activationDetails.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            ) : null
          }
          onClose={() => setActivationError(null)}
        />
      ) : null}

      <QueryBoundary
        loading={groupsQuery.isLoading}
        error={groupsQuery.error}
        empty={!groupsQuery.data?.length}
        emptyText="尚无企业专属群"
      >
        <Row gutter={[16, 16]}>
          {groupsQuery.data?.map((group) => (
            <Col xs={24} xl={12} key={group.id}>
              <Card
                title={
                  <Space>
                    <WechatOutlined />
                    <span>{group.display_name}</span>
                  </Space>
                }
                extra={
                  <Tag color={statusColor[group.status]}>{group.status}</Tag>
                }
              >
                <Descriptions column={1} size="small">
                  <Descriptions.Item label="合作方向">
                    {group.direction === "SUPPLIER"
                      ? "上游供应商"
                      : "下游采购商"}
                  </Descriptions.Item>
                  <Descriptions.Item label="合作企业">
                    {group.partner_org_name}
                  </Descriptions.Item>
                  <Descriptions.Item label="群绑定引用">
                    <Typography.Text code>
                      {group.provider_group_ref ?? "未登记"}
                    </Typography.Text>
                  </Descriptions.Item>
                  <Descriptions.Item label="成员 / 已验证">
                    {group.member_count} / {group.verified_binding_count}
                  </Descriptions.Item>
                  <Descriptions.Item label="在线设备">
                    {group.active_device_count}
                  </Descriptions.Item>
                </Descriptions>
                <Row gutter={12} style={{ marginTop: 12 }}>
                  <Col span={8}>
                    <Statistic
                      title="身份核验"
                      value={group.verified_binding_count}
                      prefix={<SafetyCertificateOutlined />}
                    />
                  </Col>
                  <Col span={8}>
                    <Statistic
                      title="群记录版本"
                      value={group.version}
                      prefix="v"
                    />
                  </Col>
                  <Col span={8}>
                    <Statistic
                      title="设备"
                      value={group.active_device_count}
                      prefix={<DesktopOutlined />}
                    />
                  </Col>
                </Row>
                {canManage ? (
                  <Space wrap style={{ marginTop: 18 }}>
                    {["DRAFT", "GROUP_PENDING"].includes(group.status) ? (
                      <Button
                        onClick={() => {
                          evidenceForm.setFieldsValue({
                            provider_group_ref: group.provider_group_ref ?? "",
                            display_name: group.display_name,
                          });
                          setEvidenceGroup(group);
                        }}
                      >
                        登记群证据
                      </Button>
                    ) : null}
                    {group.status === "BIND_PENDING" ? (
                      <Button onClick={() => setMemberMapGroup(group)}>
                        映射群成员
                      </Button>
                    ) : null}
                    {group.status === "BIND_PENDING" ? (
                      <Button
                        type="primary"
                        icon={<CheckCircleOutlined />}
                        loading={activateGroup.isPending}
                        onClick={() => activateGroup.mutate(group)}
                      >
                        执行开户检查并激活
                      </Button>
                    ) : null}
                    <Button
                      icon={<ApiOutlined />}
                      loading={registerDevice.isPending}
                      onClick={() => registerDevice.mutate(group)}
                    >
                      登记 Mock 设备
                    </Button>
                  </Space>
                ) : null}
              </Card>
            </Col>
          ))}
        </Row>
      </QueryBoundary>

      <Modal
        title="创建企业专属群记录"
        open={groupOpen}
        okText="创建群记录"
        confirmLoading={createGroup.isPending}
        onCancel={() => setGroupOpen(false)}
        onOk={() => groupForm.submit()}
      >
        <Alert
          type="info"
          showIcon
          message="不向真实微信发起任何操作"
          description="Mock 环境下只登记平台群主键和合成外部引用，真实建群、邀请仍需后续设备验收。"
          style={{ marginBottom: 18 }}
        />
        <Form
          form={groupForm}
          layout="vertical"
          requiredMark={false}
          onFinish={(values) => createGroup.mutate(values)}
        >
          <Form.Item
            name="relationship_id"
            label="合作关系"
            rules={[{ required: true }]}
          >
            <Select
              placeholder="选择合作关系"
              options={relationshipsQuery.data?.map((relationship) => ({
                value: relationship.id,
                label: `${relationship.partner_org_name} · ${
                  relationship.direction === "SUPPLIER" ? "上游" : "下游"
                }`,
              }))}
            />
          </Form.Item>
          <Form.Item
            name="display_name"
            label="企业群显示名"
            rules={[{ required: true, min: 2 }]}
          >
            <Input placeholder="供应商名称 × 我方 · 业务群" />
          </Form.Item>
          <Form.Item name="provider_group_ref" label="Mock 外部群引用（可选）">
            <Input placeholder="mock-group-..." />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="绑定我的微信身份"
        open={bindingOpen}
        okText={challenge ? "验证并绑定" : "生成一次性验证码"}
        confirmLoading={bindingChallenge.isPending || verifyBinding.isPending}
        onCancel={() => {
          setBindingOpen(false);
          setChallenge(null);
          bindingForm.resetFields();
        }}
        onOk={() => {
          if (challenge) {
            verifyBinding.mutate();
          } else {
            bindingForm.submit();
          }
        }}
      >
        {!challenge ? (
          <Form
            form={bindingForm}
            layout="vertical"
            requiredMark={false}
            onFinish={(values) => bindingChallenge.mutate(values)}
          >
            <Form.Item
              name="display_name"
              label="微信显示名"
              rules={[{ required: true }]}
            >
              <Input placeholder="仅显示名不能作为授权依据" />
            </Form.Item>
            <Form.Item
              name="stable_external_id"
              label="稳定外部标识（有则填写）"
              extra="缺失时证据等级为仅显示名，高风险操作仍需人工核验。"
            >
              <Input placeholder="wxid / 设备侧稳定标识（合成测试可留空）" />
            </Form.Item>
          </Form>
        ) : (
          <Space direction="vertical" size={16} style={{ width: "100%" }}>
            <Alert
              type="warning"
              showIcon
              message={`一次性验证码：${challenge.challenge_code}`}
              description={`${challenge.warning} 有效期至 ${new Date(challenge.expires_at).toLocaleString("zh-CN")}`}
            />
            <Input
              value={verificationCode}
              onChange={(event) => setVerificationCode(event.target.value)}
              maxLength={6}
              inputMode="numeric"
              placeholder="输入 6 位验证码"
              size="large"
            />
          </Space>
        )}
      </Modal>

      <Modal
        title="Mock 设备已登记"
        open={Boolean(deviceResult)}
        footer={null}
        onCancel={() => setDeviceResult(null)}
      >
        <Space direction="vertical" size={16} style={{ width: "100%" }}>
          <Alert
            type="warning"
            showIcon
            message="设备密钥仅显示一次"
            description={deviceResult?.warning}
          />
          <Input.TextArea
            value={deviceResult?.device_key ?? ""}
            rows={3}
            readOnly
          />
          <Typography.Text type="secondary">
            设备已加入群分配。启动本地 Agent
            后发送心跳，任务只会由在线设备领取。
          </Typography.Text>
        </Space>
      </Modal>

      <Modal
        title={`登记群证据 · ${evidenceGroup?.display_name ?? ""}`}
        open={Boolean(evidenceGroup)}
        okText="登记并进入核验"
        confirmLoading={updateEvidence.isPending}
        onCancel={() => setEvidenceGroup(null)}
        onOk={() => evidenceForm.submit()}
      >
        <Alert
          type="info"
          showIcon
          message="显示名不是群主键"
          description="平台以群记录 ID 与关系绑定授权；外部引用仅作为人工核验证据。"
          style={{ marginBottom: 18 }}
        />
        <Form
          form={evidenceForm}
          layout="vertical"
          requiredMark={false}
          onFinish={(values) => {
            if (evidenceGroup) {
              updateEvidence.mutate({ group: evidenceGroup, values });
            }
          }}
        >
          <Form.Item
            name="provider_group_ref"
            label="实际群引用 / 证据编号"
            rules={[{ required: true }]}
          >
            <Input placeholder="mock-group-..." />
          </Form.Item>
          <Form.Item name="display_name" label="群显示名">
            <Input />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`映射已验证群成员 · ${memberMapGroup?.display_name ?? ""}`}
        open={Boolean(memberMapGroup)}
        okText="完成映射"
        confirmLoading={mapGroupMember.isPending}
        onCancel={() => setMemberMapGroup(null)}
        onOk={() => memberMapForm.submit()}
      >
        <Form
          form={memberMapForm}
          layout="vertical"
          requiredMark={false}
          onFinish={(values) => {
            const identity = identitiesQuery.data?.find(
              (item) => item.identity_id === values.identity_id,
            );
            if (memberMapGroup && identity) {
              mapGroupMember.mutate({ group: memberMapGroup, identity });
            }
          }}
        >
          <Form.Item
            name="identity_id"
            label="已验证微信身份与系统成员"
            rules={[{ required: true }]}
          >
            <Select
              showSearch
              optionFilterProp="label"
              options={identitiesQuery.data?.map((identity) => ({
                value: identity.identity_id,
                label: `${identity.member_name} · ${identity.display_name} · ${identity.evidence_level}`,
              }))}
            />
          </Form.Item>
        </Form>
      </Modal>
    </Space>
  );
}
