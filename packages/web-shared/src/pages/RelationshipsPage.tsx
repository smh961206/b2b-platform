import { PlusOutlined, SafetyCertificateOutlined } from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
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
import { useState } from "react";

import { QueryBoundary, statusColor } from "../components/DataState";
import { api, ApiError, idempotencyKey } from "../lib/api";
import { useSession } from "../session";
import type { Organization, Relationship } from "../types";

interface OrganizationForm {
  name: string;
  legal_name: string;
}

interface RelationshipForm {
  partner_org_id: string;
  direction: "SUPPLIER" | "CUSTOMER";
  code: string;
}

export function RelationshipsPage() {
  const session = useSession();
  const { message } = App.useApp();
  const queryClient = useQueryClient();
  const screens = Grid.useBreakpoint();
  const [organizationOpen, setOrganizationOpen] = useState(false);
  const [relationshipOpen, setRelationshipOpen] = useState(false);
  const [organizationForm] = Form.useForm<OrganizationForm>();
  const [relationshipForm] = Form.useForm<RelationshipForm>();
  const canManage = session.hasPermission("relationship.manage");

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

  const createOrganization = useMutation({
    mutationFn: (values: OrganizationForm) =>
      api.post<Organization>(
        "/organizations",
        values,
        idempotencyKey("organization"),
        session.membershipId,
      ),
    onSuccess: () => {
      message.success("合作企业已创建，可在“建立合作关系”时选择");
      setOrganizationOpen(false);
      organizationForm.resetFields();
      void queryClient.invalidateQueries({ queryKey: ["organizations"] });
    },
    onError: (error) =>
      message.error(error instanceof ApiError ? error.message : "创建企业失败"),
  });

  const createRelationship = useMutation({
    mutationFn: (values: RelationshipForm) =>
      api.post<Relationship>(
        "/relationships",
        values,
        idempotencyKey("relationship"),
        session.membershipId,
      ),
    onSuccess: () => {
      message.success("合作关系与建群任务已创建");
      setRelationshipOpen(false);
      relationshipForm.resetFields();
      void queryClient.invalidateQueries({ queryKey: ["relationships"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (error) =>
      message.error(error instanceof ApiError ? error.message : "创建关系失败"),
  });

  const partnerOrganizations =
    organizationsQuery.data?.filter(
      (organization) => organization.org_type === "PARTNER",
    ) ?? [];

  const columns = [
    {
      title: "合作企业",
      dataIndex: "partner_org_name",
      key: "partner_org_name",
      render: (value: string, record: Relationship) => (
        <Space direction="vertical" size={0}>
          <Typography.Text strong>{value}</Typography.Text>
          <Typography.Text type="secondary">{record.code}</Typography.Text>
        </Space>
      ),
    },
    {
      title: "方向",
      dataIndex: "direction",
      key: "direction",
      render: (value: string) => (
        <Tag color={value === "SUPPLIER" ? "geekblue" : "cyan"}>
          {value === "SUPPLIER" ? "上游供应商" : "下游采购商"}
        </Tag>
      ),
    },
    {
      title: "状态",
      dataIndex: "status",
      key: "status",
      render: (value: string) => (
        <Tag color={statusColor[value]}>
          {value === "ACTIVE" ? "有效" : value}
        </Tag>
      ),
    },
    {
      title: "专属业务群",
      key: "group",
      render: (_: unknown, record: Relationship) =>
        record.active_group_id ? (
          <Tag color="success">已激活</Tag>
        ) : (
          <Tag color="warning">待开户</Tag>
        ),
    },
    {
      title: "记录版本",
      dataIndex: "version",
      key: "version",
      render: (value: number) => (
        <Typography.Text code>v{value}</Typography.Text>
      ),
    },
  ];

  const content = (
    <QueryBoundary
      loading={relationshipsQuery.isLoading}
      error={relationshipsQuery.error}
      empty={!relationshipsQuery.data?.length}
      emptyText="尚未建立合作关系"
    >
      {screens.md ? (
        <Table
          rowKey="id"
          columns={columns}
          dataSource={relationshipsQuery.data}
          pagination={false}
          scroll={{ x: 760 }}
        />
      ) : (
        <Space direction="vertical" size={12} style={{ width: "100%" }}>
          {relationshipsQuery.data?.map((relationship) => (
            <Card key={relationship.id} size="small">
              <Space direction="vertical" style={{ width: "100%" }}>
                <Space wrap>
                  <Typography.Text strong>
                    {relationship.partner_org_name}
                  </Typography.Text>
                  <Tag
                    color={
                      relationship.direction === "SUPPLIER"
                        ? "geekblue"
                        : "cyan"
                    }
                  >
                    {relationship.direction === "SUPPLIER"
                      ? "供应商"
                      : "采购商"}
                  </Tag>
                  {relationship.active_group_id ? (
                    <Tag color="success">群已激活</Tag>
                  ) : (
                    <Tag color="warning">待开户</Tag>
                  )}
                </Space>
                <Typography.Text type="secondary">
                  关系编号 {relationship.code} · v{relationship.version}
                </Typography.Text>
              </Space>
            </Card>
          ))}
        </Space>
      )}
    </QueryBoundary>
  );

  return (
    <Space direction="vertical" size={20} style={{ width: "100%" }}>
      <div
        style={{ display: "flex", justifyContent: "space-between", gap: 16 }}
      >
        <div>
          <Typography.Title level={2} style={{ margin: 0 }}>
            {canManage ? "企业与合作关系" : "我的合作关系"}
          </Typography.Title>
          <Typography.Text type="secondary">
            同一合作企业可以同时具备上下游关系，但单据、群和授权必须分离。
          </Typography.Text>
        </div>
        {canManage ? (
          <Space wrap>
            <Button
              icon={<PlusOutlined />}
              onClick={() => setOrganizationOpen(true)}
            >
              新建合作企业
            </Button>
            <Button
              type="primary"
              icon={<SafetyCertificateOutlined />}
              onClick={() => setRelationshipOpen(true)}
            >
              建立合作关系
            </Button>
          </Space>
        ) : null}
      </div>

      <Card>{content}</Card>

      {canManage && partnerOrganizations.length ? (
        <Card size="small" title="已登记合作企业">
          <Space wrap size={[8, 8]}>
            {partnerOrganizations.map((organization) => (
              <Tag
                key={organization.id}
                color={organization.is_relation_bound ? "success" : "warning"}
              >
                {organization.name} ·{" "}
                {organization.is_relation_bound ? "已建立关系" : "待建立关系"}
              </Tag>
            ))}
          </Space>
        </Card>
      ) : null}

      <Modal
        title="新建合作企业"
        open={organizationOpen}
        confirmLoading={createOrganization.isPending}
        onCancel={() => setOrganizationOpen(false)}
        onOk={() => organizationForm.submit()}
        okText="创建企业"
      >
        <Form
          form={organizationForm}
          layout="vertical"
          requiredMark={false}
          onFinish={(values) => createOrganization.mutate(values)}
        >
          <Form.Item
            name="name"
            label="企业简称"
            rules={[{ required: true, min: 2, max: 120 }]}
          >
            <Input placeholder="例如：华东材料演示" />
          </Form.Item>
          <Form.Item
            name="legal_name"
            label="法定名称"
            rules={[
              { required: true, message: "请输入法定名称" },
              { min: 2, max: 200 },
            ]}
          >
            <Input placeholder="请输入营业执照上的法定名称" />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="建立合作关系"
        open={relationshipOpen}
        confirmLoading={createRelationship.isPending}
        onCancel={() => setRelationshipOpen(false)}
        onOk={() => relationshipForm.submit()}
        okText="创建并生成建群任务"
      >
        <Form
          form={relationshipForm}
          layout="vertical"
          requiredMark={false}
          onFinish={(values) => createRelationship.mutate(values)}
        >
          <Form.Item
            name="partner_org_id"
            label="合作企业"
            rules={[{ required: true, message: "请选择合作企业" }]}
          >
            <Select
              showSearch
              optionFilterProp="label"
              options={partnerOrganizations.map((organization) => ({
                value: organization.id,
                label: `${organization.name} · ${
                  organization.is_relation_bound ? "已建立关系" : "待建立关系"
                }`,
              }))}
              placeholder="选择已登记的外部企业"
            />
          </Form.Item>
          <Form.Item
            name="direction"
            label="合作方向"
            rules={[{ required: true }]}
          >
            <Select
              options={[
                { value: "SUPPLIER", label: "上游供应商" },
                { value: "CUSTOMER", label: "下游采购商" },
              ]}
            />
          </Form.Item>
          <Form.Item
            name="code"
            label="内部关系编号"
            rules={[
              { required: true, message: "请输入关系编号" },
              {
                pattern: /^[A-Z0-9_-]+$/,
                message: "仅允许大写字母、数字、_ 和 -",
              },
            ]}
          >
            <Input
              placeholder="SUP-2026-001"
              onChange={(event) =>
                relationshipForm.setFieldValue(
                  "code",
                  event.target.value.toUpperCase(),
                )
              }
            />
          </Form.Item>
        </Form>
      </Modal>
    </Space>
  );
}
