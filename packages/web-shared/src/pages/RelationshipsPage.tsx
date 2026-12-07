import { PlusOutlined } from "@ant-design/icons";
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
  const [archiveTarget, setArchiveTarget] = useState<Organization | null>(null);
  const [partnerForm] = Form.useForm<PartnerForm>();
  const [archiveForm] = Form.useForm<{ reason: string }>();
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
  const unlinkedPartnerOrganizations = partnerOrganizations.filter(
    (organization) => !organization.is_relation_bound,
  );

  const archiveUnlinkedOrganization = useMutation({
    mutationFn: ({
      organization,
      reason,
    }: {
      organization: Organization;
      reason: string;
    }) =>
      api.post(
        `/organizations/${organization.id}/archive-unlinked`,
        { reason },
        idempotencyKey("archive-unlinked-organization"),
        session.membershipId,
      ),
    onSuccess: () => {
      message.success("待处理企业档案已归档");
      setArchiveTarget(null);
      archiveForm.resetFields();
      void queryClient.invalidateQueries({ queryKey: ["organizations"] });
    },
    onError: (error) =>
      message.error(
        error instanceof ApiError ? error.message : "归档企业档案失败",
      ),
  });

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
          <Tag color="warning">群待激活</Tag>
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
                    <Tag color="warning">群待激活</Tag>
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
            一个合作企业只能绑定上游供应商或下游采购商之一，企业与关系一次创建。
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

      {canManage && unlinkedPartnerOrganizations.length ? (
        <Card size="small" title="待处理企业档案">
          <Alert
            type="warning"
            showIcon
            message="检测到历史遗留的未关联企业档案"
            description="这些档案来自旧版两步流程，不会产生业务关系。请确认后在右侧归档清理。"
            style={{ marginBottom: 14 }}
          />
          <Space direction="vertical" size={10} style={{ width: "100%" }}>
            {unlinkedPartnerOrganizations.map((organization) => (
              <div
                key={organization.id}
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  gap: 12,
                  flexWrap: "wrap",
                }}
              >
                <Space direction="vertical" size={0}>
                  <Typography.Text strong>{organization.name}</Typography.Text>
                  <Typography.Text type="secondary">
                    {organization.legal_name ?? "无法定名称"} · 未建立合作关系
                  </Typography.Text>
                </Space>
                <Button
                  danger
                  size="small"
                  onClick={() => setArchiveTarget(organization)}
                >
                  归档清理
                </Button>
              </div>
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

      <Modal
        title="归档待处理企业档案"
        open={Boolean(archiveTarget)}
        okText="确认归档"
        okButtonProps={{ danger: true }}
        confirmLoading={archiveUnlinkedOrganization.isPending}
        onCancel={() => setArchiveTarget(null)}
        onOk={() => archiveForm.submit()}
      >
        <Alert
          type="warning"
          showIcon
          message={archiveTarget?.name}
          description="该操作只归档未关联企业档案，不删除审计和历史记录。"
          style={{ marginBottom: 16 }}
        />
        <Form
          form={archiveForm}
          layout="vertical"
          requiredMark={false}
          onFinish={(values) => {
            if (archiveTarget) {
              archiveUnlinkedOrganization.mutate({
                organization: archiveTarget,
                reason: values.reason,
              });
            }
          }}
        >
          <Form.Item
            name="reason"
            label="归档原因"
            rules={[{ required: true, min: 2, max: 500 }]}
          >
            <Input.TextArea
              rows={3}
              placeholder="例如：旧版流程遗留，确认无业务关系"
            />
          </Form.Item>
        </Form>
      </Modal>
    </Space>
  );
}
