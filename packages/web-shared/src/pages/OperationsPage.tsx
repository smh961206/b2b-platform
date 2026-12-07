import { useQuery } from "@tanstack/react-query";
import { Card, Descriptions, Space, Table, Tabs, Tag, Typography } from "antd";

import { QueryBoundary, statusColor } from "../components/DataState";
import { api } from "../lib/api";
import { useSession } from "../session";
import type { AuditRecord, OperationTask, OutboxRecord } from "../types";

export function OperationsPage() {
  const session = useSession();
  const tasks = useQuery({
    queryKey: ["operations-tasks", session.membershipId],
    queryFn: () =>
      api.get<OperationTask[]>("/operations/tasks", {
        membershipId: session.membershipId,
      }),
  });
  const audit = useQuery({
    queryKey: ["operations-audit", session.membershipId],
    queryFn: () =>
      api.get<AuditRecord[]>("/operations/audit", {
        membershipId: session.membershipId,
      }),
  });
  const outbox = useQuery({
    queryKey: ["operations-outbox", session.membershipId],
    queryFn: () =>
      api.get<OutboxRecord[]>("/operations/outbox", {
        membershipId: session.membershipId,
      }),
  });

  const taskTab = (
    <QueryBoundary
      loading={tasks.isLoading}
      error={tasks.error}
      empty={!tasks.data?.length}
      emptyText="当前没有任务"
    >
      <Table
        rowKey="id"
        pagination={false}
        dataSource={tasks.data}
        scroll={{ x: 760 }}
        columns={[
          {
            title: "任务",
            key: "task",
            render: (_: unknown, record: OperationTask) => (
              <Space direction="vertical" size={0}>
                <Typography.Text strong>{record.type}</Typography.Text>
                <Typography.Text type="secondary">{record.id}</Typography.Text>
              </Space>
            ),
          },
          {
            title: "状态",
            dataIndex: "status",
            render: (value: string) => (
              <Tag color={statusColor[value]}>{value}</Tag>
            ),
          },
          { title: "优先级", dataIndex: "priority" },
          {
            title: "业务对象",
            dataIndex: "subject_id",
            render: (value: string) => (
              <Typography.Text code>{value}</Typography.Text>
            ),
          },
          {
            title: "创建时间",
            dataIndex: "created_at",
            render: (value: string) => new Date(value).toLocaleString("zh-CN"),
          },
        ]}
      />
    </QueryBoundary>
  );

  const auditTab = (
    <QueryBoundary
      loading={audit.isLoading}
      error={audit.error}
      empty={!audit.data?.length}
      emptyText="尚无操作审计"
    >
      <Table
        rowKey="id"
        pagination={false}
        dataSource={audit.data}
        scroll={{ x: 900 }}
        columns={[
          { title: "动作", dataIndex: "action" },
          { title: "对象类型", dataIndex: "subject_type" },
          {
            title: "对象",
            dataIndex: "subject_id",
            render: (value: string) => (
              <Typography.Text code>{value}</Typography.Text>
            ),
          },
          {
            title: "变更摘要",
            dataIndex: "after",
            render: (value: Record<string, unknown> | null) =>
              value ? (
                <Typography.Text ellipsis style={{ maxWidth: 260 }}>
                  {JSON.stringify(value)}
                </Typography.Text>
              ) : (
                "—"
              ),
          },
          {
            title: "追踪 ID",
            dataIndex: "trace_id",
            render: (value: string) => (
              <Typography.Text copyable={{ text: value }} code>
                {value.slice(0, 8)}
              </Typography.Text>
            ),
          },
          {
            title: "时间",
            dataIndex: "occurred_at",
            render: (value: string) => new Date(value).toLocaleString("zh-CN"),
          },
        ]}
      />
    </QueryBoundary>
  );

  const outboxTab = (
    <QueryBoundary
      loading={outbox.isLoading}
      error={outbox.error}
      empty={!outbox.data?.length}
      emptyText="Outbox 暂无事件"
    >
      <Table
        rowKey="event_id"
        pagination={false}
        dataSource={outbox.data}
        scroll={{ x: 800 }}
        columns={[
          { title: "事件类型", dataIndex: "event_type" },
          {
            title: "聚合",
            key: "aggregate",
            render: (_: unknown, record: OutboxRecord) => (
              <Typography.Text>
                {record.aggregate_type} / {record.aggregate_id.slice(0, 8)}
              </Typography.Text>
            ),
          },
          {
            title: "状态",
            dataIndex: "status",
            render: (value: string) => (
              <Tag color={statusColor[value]}>{value}</Tag>
            ),
          },
          { title: "尝试", dataIndex: "attempts" },
          {
            title: "创建时间",
            dataIndex: "created_at",
            render: (value: string) => new Date(value).toLocaleString("zh-CN"),
          },
        ]}
      />
    </QueryBoundary>
  );

  return (
    <Space direction="vertical" size={20} style={{ width: "100%" }}>
      <div>
        <Typography.Title level={2} style={{ margin: 0 }}>
          任务、审计与事件
        </Typography.Title>
        <Typography.Text type="secondary">
          审计追加记录；Outbox 与业务事务同提交，消费侧使用 Inbox 去重。
        </Typography.Text>
      </div>

      <Card>
        <Descriptions column={{ xs: 1, md: 3 }} size="small">
          <Descriptions.Item label="任务">角色/企业范围过滤</Descriptions.Item>
          <Descriptions.Item label="审计">脱敏 before/after</Descriptions.Item>
          <Descriptions.Item label="事件">
            至少一次投递 + Inbox 幂等
          </Descriptions.Item>
        </Descriptions>
      </Card>

      <Card>
        <Tabs
          items={[
            { key: "tasks", label: "任务", children: taskTab },
            { key: "audit", label: "审计", children: auditTab },
            { key: "outbox", label: "Outbox", children: outboxTab },
          ]}
        />
      </Card>
    </Space>
  );
}
