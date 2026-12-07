import {
  CopyOutlined,
  LinkOutlined,
  PlusOutlined,
  UserAddOutlined,
  WechatOutlined,
} from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Alert,
  App,
  Button,
  Card,
  Form,
  Grid,
  Input,
  Modal,
  Select,
  Space,
  Table,
  Tag,
  Typography,
} from "antd";
import { useEffect, useMemo, useState } from "react";

import { QueryBoundary, statusColor } from "../components/DataState";
import { api, ApiError, idempotencyKey } from "../lib/api";
import { useSession } from "../session";
import type { Invitation, Member, Organization, Relationship } from "../types";

interface InviteForm {
  org_id: string;
  name: string;
  login_identifier: string;
  role_codes: string[];
  title?: string;
}

interface ContactForm {
  org_id: string;
  name: string;
  title?: string;
}

interface ContactBindingChallenge {
  binding_id: string;
  identity_id: string;
  challenge_code: string;
  expires_at: string;
  warning: string;
}

const roleLabels: Record<string, string> = {
  internal_admin: "内部管理员",
  business: "业务对接",
  finance: "财务",
  support: "支持",
  supplier_admin: "供应商企业管理员",
  supplier_quoter: "供应商报价",
  supplier_shipper: "供应商发货",
  supplier_finance: "供应商财务",
  customer_admin: "采购商企业管理员",
  customer_buyer: "采购员",
  customer_finance: "采购商财务",
  customer_receiver: "收货员",
};

const internalRoles = ["internal_admin", "business", "finance", "support"];
const supplierRoles = [
  "supplier_admin",
  "supplier_quoter",
  "supplier_shipper",
  "supplier_finance",
];
const customerRoles = [
  "customer_admin",
  "customer_buyer",
  "customer_finance",
  "customer_receiver",
];

export function MembersPage() {
  const session = useSession();
  const { message } = App.useApp();
  const queryClient = useQueryClient();
  const screens = Grid.useBreakpoint();
  const [selectedOrgId, setSelectedOrgId] = useState(
    session.workspace.organization_id,
  );
  const [inviteOpen, setInviteOpen] = useState(false);
  const [contactOpen, setContactOpen] = useState(false);
  const [invitation, setInvitation] = useState<Invitation | null>(null);
  const [bindingMember, setBindingMember] = useState<Member | null>(null);
  const [bindingChallenge, setBindingChallenge] =
    useState<ContactBindingChallenge | null>(null);
  const [bindingCode, setBindingCode] = useState("");
  const [inviteForm] = Form.useForm<InviteForm>();
  const [contactForm] = Form.useForm<ContactForm>();
  const [bindingForm] = Form.useForm<{
    display_name: string;
    stable_external_id?: string;
  }>();
  const canInvite = session.hasPermission("member.manage");

  const organizationsQuery = useQuery({
    queryKey: ["organizations", session.membershipId],
    queryFn: () =>
      api.get<Organization[]>("/organizations", {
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
  const membersQuery = useQuery({
    queryKey: ["members", session.membershipId, selectedOrgId],
    queryFn: () =>
      api.get<Member[]>(`/members?org_id=${selectedOrgId}`, {
        membershipId: session.membershipId,
      }),
  });

  useEffect(() => {
    if (
      organizationsQuery.data &&
      !organizationsQuery.data.some((item) => item.id === selectedOrgId)
    ) {
      setSelectedOrgId(session.workspace.organization_id);
    }
  }, [
    organizationsQuery.data,
    selectedOrgId,
    session.workspace.organization_id,
  ]);

  const availableOrganizations =
    session.workspace.organization_type === "MERCHANT"
      ? (organizationsQuery.data ?? [])
      : (organizationsQuery.data ?? []).filter((item) => item.is_self);

  const availableRoles = useMemo(() => {
    const organization = organizationsQuery.data?.find(
      (item) => item.id === selectedOrgId,
    );
    if (!organization) {
      return [];
    }
    if (organization.org_type === "MERCHANT") {
      return internalRoles;
    }
    const relationship = relationshipsQuery.data?.find(
      (item) => item.partner_org_id === selectedOrgId,
    );
    return relationship?.direction === "SUPPLIER"
      ? supplierRoles
      : customerRoles;
  }, [organizationsQuery.data, relationshipsQuery.data, selectedOrgId]);

  const inviteMutation = useMutation({
    mutationFn: (values: InviteForm) =>
      api.post<Invitation>(
        "/members/invitations",
        values,
        idempotencyKey("member-invite"),
        session.membershipId,
      ),
    onSuccess: (data) => {
      setInviteOpen(false);
      inviteForm.resetFields();
      setInvitation(data);
      void queryClient.invalidateQueries({ queryKey: ["members"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (error) =>
      message.error(error instanceof ApiError ? error.message : "邀请成员失败"),
  });

  const contactMutation = useMutation({
    mutationFn: (values: ContactForm) =>
      api.post(
        "/members/wechat-contacts",
        values,
        idempotencyKey("wechat-contact"),
        session.membershipId,
      ),
    onSuccess: () => {
      message.success("仅微信联系人已创建，可为其发起身份验证");
      setContactOpen(false);
      contactForm.resetFields();
      void queryClient.invalidateQueries({ queryKey: ["members"] });
    },
    onError: (error) =>
      message.error(
        error instanceof ApiError ? error.message : "新增联系人失败",
      ),
  });

  const contactBindingChallenge = useMutation({
    mutationFn: (values: {
      display_name: string;
      stable_external_id?: string;
    }) =>
      api.post<ContactBindingChallenge>(
        "/wechat/bindings/challenge",
        { ...values, member_id: bindingMember?.id },
        idempotencyKey("contact-binding"),
        session.membershipId,
      ),
    onSuccess: (data) => {
      setBindingChallenge(data);
      setBindingCode("");
    },
    onError: (error) =>
      message.error(
        error instanceof ApiError ? error.message : "生成验证码失败",
      ),
  });

  const verifyContactBinding = useMutation({
    mutationFn: () =>
      api.post(
        `/wechat/bindings/${bindingChallenge?.binding_id}/verify`,
        { challenge_code: bindingCode },
        idempotencyKey("contact-binding-verify"),
        session.membershipId,
      ),
    onSuccess: () => {
      message.success("仅微信联系人身份已验证");
      setBindingMember(null);
      setBindingChallenge(null);
      bindingForm.resetFields();
    },
    onError: (error) =>
      message.error(
        error instanceof ApiError ? error.message : "验证码验证失败",
      ),
  });

  const columns = [
    {
      title: "成员",
      key: "name",
      render: (_: unknown, member: Member) => (
        <Space direction="vertical" size={0}>
          <Typography.Text strong>{member.name}</Typography.Text>
          <Typography.Text type="secondary">
            {member.title ?? "未设置岗位名称"}
          </Typography.Text>
        </Space>
      ),
    },
    {
      title: "系统岗位",
      dataIndex: "roles",
      key: "roles",
      render: (roles: string[]) => (
        <Space wrap>
          {roles.length ? (
            roles.map((role) => (
              <Tag key={role}>{roleLabels[role] ?? role}</Tag>
            ))
          ) : (
            <Tag color="warning">未授权</Tag>
          )}
        </Space>
      ),
    },
    {
      title: "状态",
      dataIndex: "status",
      key: "status",
      render: (value: string) => <Tag color={statusColor[value]}>{value}</Tag>,
    },
    {
      title: "登录账号",
      dataIndex: "has_login",
      key: "has_login",
      render: (value: boolean) =>
        value ? <Tag color="blue">已开通</Tag> : <Tag>仅邀请</Tag>,
    },
    {
      title: "操作",
      key: "action",
      render: (_: unknown, member: Member) =>
        canInvite && !member.has_login ? (
          <Button
            size="small"
            icon={<LinkOutlined />}
            onClick={() => {
              setBindingMember(member);
              setBindingChallenge(null);
            }}
          >
            绑定微信
          </Button>
        ) : null,
    },
  ];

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
            成员与岗位
          </Typography.Title>
          <Typography.Text type="secondary">
            系统账号、岗位与企业成员分开；解绑或停用后旧会话和待办失效。
          </Typography.Text>
        </div>
        <Space wrap>
          <Select
            value={selectedOrgId}
            onChange={setSelectedOrgId}
            style={{ minWidth: 220 }}
            options={availableOrganizations.map((organization) => ({
              value: organization.id,
              label: organization.name,
            }))}
          />
          {canInvite ? (
            <>
              <Button
                icon={<WechatOutlined />}
                onClick={() => {
                  contactForm.setFieldsValue({ org_id: selectedOrgId });
                  setContactOpen(true);
                }}
              >
                添加微信联系人
              </Button>
              <Button
                type="primary"
                icon={<UserAddOutlined />}
                onClick={() => {
                  inviteForm.setFieldsValue({ org_id: selectedOrgId });
                  setInviteOpen(true);
                }}
              >
                邀请成员
              </Button>
            </>
          ) : null}
        </Space>
      </div>

      <Card>
        <QueryBoundary
          loading={membersQuery.isLoading}
          error={membersQuery.error}
          empty={!membersQuery.data?.length}
          emptyText="该企业尚无成员"
        >
          {screens.md ? (
            <Table
              rowKey="id"
              columns={columns}
              dataSource={membersQuery.data}
              pagination={false}
              scroll={{ x: 700 }}
            />
          ) : (
            <Space direction="vertical" size={12} style={{ width: "100%" }}>
              {membersQuery.data?.map((member) => (
                <Card key={member.id} size="small">
                  <Space direction="vertical" size={6}>
                    <Space wrap>
                      <Typography.Text strong>{member.name}</Typography.Text>
                      <Tag color={statusColor[member.status]}>
                        {member.status}
                      </Tag>
                    </Space>
                    <Space wrap>
                      {member.roles.map((role) => (
                        <Tag key={role}>{roleLabels[role] ?? role}</Tag>
                      ))}
                    </Space>
                    <Typography.Text type="secondary">
                      {member.has_login ? "已开通网页账号" : "仅邀请"}
                    </Typography.Text>
                    {canInvite && !member.has_login ? (
                      <Button
                        size="small"
                        icon={<LinkOutlined />}
                        onClick={() => {
                          setBindingMember(member);
                          setBindingChallenge(null);
                        }}
                      >
                        绑定微信
                      </Button>
                    ) : null}
                  </Space>
                </Card>
              ))}
            </Space>
          )}
        </QueryBoundary>
      </Card>

      <Modal
        title="邀请成员"
        open={inviteOpen}
        okText="生成一次性邀请"
        okButtonProps={{ icon: <PlusOutlined /> }}
        confirmLoading={inviteMutation.isPending}
        onCancel={() => setInviteOpen(false)}
        onOk={() => inviteForm.submit()}
      >
        <Form
          form={inviteForm}
          layout="vertical"
          requiredMark={false}
          onFinish={(values) => inviteMutation.mutate(values)}
        >
          <Form.Item
            name="org_id"
            label="所属企业"
            rules={[{ required: true }]}
          >
            <Select
              disabled={session.workspace.organization_type !== "MERCHANT"}
              onChange={(value) => inviteForm.setFieldValue("org_id", value)}
              options={availableOrganizations.map((organization) => ({
                value: organization.id,
                label: organization.name,
              }))}
            />
          </Form.Item>
          <Form.Item name="name" label="成员姓名" rules={[{ required: true }]}>
            <Input placeholder="合成测试人员" />
          </Form.Item>
          <Form.Item name="title" label="岗位名称（可选）">
            <Input placeholder="例如：报价 / 财务 / 收货" />
          </Form.Item>
          <Form.Item
            name="login_identifier"
            label="登录账号"
            rules={[
              { required: true },
              { type: "email", message: "请输入有效邮箱" },
            ]}
          >
            <Input placeholder="member@example.com" autoComplete="off" />
          </Form.Item>
          <Form.Item
            name="role_codes"
            label="系统岗位"
            rules={[{ required: true, message: "至少选择一个岗位" }]}
          >
            <Select
              mode="multiple"
              options={availableRoles.map((role) => ({
                value: role,
                label: roleLabels[role] ?? role,
              }))}
            />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="一次性邀请已生成"
        open={Boolean(invitation)}
        footer={null}
        onCancel={() => setInvitation(null)}
      >
        <Space direction="vertical" size={16} style={{ width: "100%" }}>
          <Alert
            type="warning"
            showIcon
            message="邀请令牌仅显示一次"
            description="请通过受控渠道交付给成员。令牌不是业务授权，注册后仍需校验企业、岗位和会话状态。"
          />
          <div>
            <Typography.Text type="secondary">登录账号</Typography.Text>
            <Typography.Paragraph copyable>
              {invitation?.login_identifier}
            </Typography.Paragraph>
          </div>
          <div>
            <Typography.Text type="secondary">邀请令牌</Typography.Text>
            <Input.TextArea
              value={invitation?.invitation_token ?? ""}
              rows={4}
              readOnly
            />
          </div>
          <Button
            icon={<CopyOutlined />}
            onClick={() => {
              void navigator.clipboard.writeText(
                invitation?.invitation_token ?? "",
              );
              message.success("邀请令牌已复制");
            }}
          >
            复制令牌
          </Button>
        </Space>
      </Modal>

      <Modal
        title="添加仅微信联系人"
        open={contactOpen}
        okText="创建联系人"
        confirmLoading={contactMutation.isPending}
        onCancel={() => setContactOpen(false)}
        onOk={() => contactForm.submit()}
      >
        <Alert
          type="info"
          showIcon
          message="联系人暂不拥有网页登录权限"
          description="需由管理员核验微信身份后映射到企业群；网页注册仍需另行邀请和授权。"
          style={{ marginBottom: 18 }}
        />
        <Form
          form={contactForm}
          layout="vertical"
          requiredMark={false}
          onFinish={(values) => contactMutation.mutate(values)}
        >
          <Form.Item
            name="org_id"
            label="所属企业"
            rules={[{ required: true }]}
          >
            <Select
              disabled={session.workspace.organization_type !== "MERCHANT"}
              options={availableOrganizations.map((organization) => ({
                value: organization.id,
                label: organization.name,
              }))}
            />
          </Form.Item>
          <Form.Item
            name="name"
            label="联系人姓名"
            rules={[{ required: true }]}
          >
            <Input placeholder="合成联系人" />
          </Form.Item>
          <Form.Item name="title" label="业务身份（可选）">
            <Input placeholder="如：供应商业务、采购跟单" />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`绑定微信身份 · ${bindingMember?.name ?? ""}`}
        open={Boolean(bindingMember)}
        okText={bindingChallenge ? "验证并绑定" : "生成一次性验证码"}
        confirmLoading={
          contactBindingChallenge.isPending || verifyContactBinding.isPending
        }
        onCancel={() => {
          setBindingMember(null);
          setBindingChallenge(null);
          bindingForm.resetFields();
        }}
        onOk={() => {
          if (bindingChallenge) {
            verifyContactBinding.mutate();
          } else {
            bindingForm.submit();
          }
        }}
      >
        {!bindingChallenge ? (
          <Form
            form={bindingForm}
            layout="vertical"
            requiredMark={false}
            onFinish={(values) => contactBindingChallenge.mutate(values)}
          >
            <Form.Item
              name="display_name"
              label="微信显示名"
              rules={[{ required: true }]}
            >
              <Input placeholder="仅作为显示证据，不作为授权依据" />
            </Form.Item>
            <Form.Item
              name="stable_external_id"
              label="稳定外部标识（有则填写）"
            >
              <Input placeholder="设备侧稳定标识" />
            </Form.Item>
          </Form>
        ) : (
          <Space direction="vertical" size={16} style={{ width: "100%" }}>
            <Alert
              type="warning"
              showIcon
              message={`一次性验证码：${bindingChallenge.challenge_code}`}
              description={`${bindingChallenge.warning} 有效期至 ${new Date(bindingChallenge.expires_at).toLocaleString("zh-CN")}`}
            />
            <Input
              value={bindingCode}
              maxLength={6}
              inputMode="numeric"
              onChange={(event) => setBindingCode(event.target.value)}
              placeholder="输入 6 位验证码"
            />
          </Space>
        )}
      </Modal>
    </Space>
  );
}
