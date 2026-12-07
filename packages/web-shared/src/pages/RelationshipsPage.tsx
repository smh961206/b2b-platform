import { PlusOutlined } from "@ant-design/icons";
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

interface PartnerForm {
  name: string;
  legal_name: string;
  direction: "SUPPLIER" | "CUSTOMER";
}

export function RelationshipsPage() {
  const session = useSession();
  const { message } = App.useApp();
  const queryClient = useQueryClient();
  const screens = Grid.useBreakpoint();
  const [partnerOpen, setPartnerOpen] = useState(false);
  const [partnerForm] = Form.useForm<PartnerForm>();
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

  const createPartnerRelationship = useMutation({
    mutationFn: (values: PartnerForm) =>
      api.post<Relationship>(
        "/partner-relationships",
        values,
        idempotencyKey("partner-relationship"),
        session.membershipId,
      ),
    onSuccess: (relationship) => {
      message.success(`合作企业已创建，关系编号 ${relationship.code}`);
      setPartnerOpen(false);
      partnerForm.resetFields();
      void queryClient.invalidateQueries({ queryKey: ["organizations"] });
      void queryClient.invalidateQueries({ queryKey: ["relationships"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (error) =>
      message.error(
        error instanceof ApiError
          ? error.message
          : "创建合作企业并建立关系失败",
      ),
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
          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={() => setPartnerOpen(true)}
          >
            新增合作企业
          </Button>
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
                {organization.is_relation_bound
                  ? organization.relationship_direction === "SUPPLIER"
                    ? "上游供应商"
                    : "下游采购商"
                  : "待建立关系"}
              </Tag>
            ))}
          </Space>
        </Card>
      ) : null}

      <Modal
        title="新增合作企业并建立合作关系"
        open={partnerOpen}
        confirmLoading={createPartnerRelationship.isPending}
        onCancel={() => setPartnerOpen(false)}
        onOk={() => partnerForm.submit()}
        okText="创建并生成建群任务"
      >
        <Form
          form={partnerForm}
          layout="vertical"
          requiredMark={false}
          onFinish={(values) => createPartnerRelationship.mutate(values)}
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
          <Form.Item
            name="direction"
            label="合作身份"
            extra="一个企业只能绑定一种合作身份，保存后不能重复建立另一种关系。"
            rules={[{ required: true, message: "请选择合作身份" }]}
          >
            <Select
              options={[
                { value: "SUPPLIER", label: "上游供应商" },
                { value: "CUSTOMER", label: "下游采购商" },
              ]}
            />
          </Form.Item>
        </Form>
      </Modal>
    </Space>
  );
}
