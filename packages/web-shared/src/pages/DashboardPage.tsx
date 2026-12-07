import {
  ApartmentOutlined,
  CheckCircleOutlined,
  ClockCircleOutlined,
  ContactsOutlined,
  WechatOutlined,
} from "@ant-design/icons";
import { useQuery } from "@tanstack/react-query";
import {
  Alert,
  Button,
  Card,
  Col,
  Row,
  Space,
  Statistic,
  Tag,
  Typography,
} from "antd";
import { useNavigate } from "react-router-dom";

import { QueryBoundary } from "../components/DataState";
import { api } from "../lib/api";
import { useSession } from "../session";
import type { DashboardData } from "../types";

export function DashboardPage() {
  const session = useSession();
  const navigate = useNavigate();
  const query = useQuery({
    queryKey: ["dashboard", session.membershipId],
    queryFn: () =>
      api.get<DashboardData>("/dashboard", {
        membershipId: session.membershipId,
      }),
  });
  const data = query.data;

  return (
    <Space direction="vertical" size={20} style={{ width: "100%" }}>
      <div>
        <Typography.Title level={2} style={{ margin: 0 }}>
          {session.workspace.organization_name}
        </Typography.Title>
        <Typography.Text type="secondary">
          当前岗位：{session.workspace.roles.join(" / ")} ·{" "}
          {session.workspace.organization_type === "MERCHANT"
            ? "内部企业"
            : "外部企业"}
        </Typography.Text>
      </div>

      <Alert
        type="info"
        showIcon
        message="当前为 P1 基础工程环境"
        description="组织、成员、权限与专属群使用真实数据库；所有真实微信发送和资金动作保持关闭，业务闭环将在后续阶段接入。"
        action={
          <Tag color="green" icon={<CheckCircleOutlined />}>
            Mock 隔离
          </Tag>
        }
      />

      <QueryBoundary loading={query.isLoading} error={query.error}>
        <Row gutter={[16, 16]}>
          <Col xs={12} lg={6}>
            <Card>
              <Statistic
                title="授权合作关系"
                value={data?.relationships ?? 0}
                prefix={<ApartmentOutlined />}
              />
              <Typography.Text type="secondary">
                上游 {data?.suppliers ?? 0} · 下游 {data?.customers ?? 0}
              </Typography.Text>
            </Card>
          </Col>
          <Col xs={12} lg={6}>
            <Card>
              <Statistic
                title="有效企业成员"
                value={data?.members ?? 0}
                prefix={<ContactsOutlined />}
              />
            </Card>
          </Col>
          <Col xs={12} lg={6}>
            <Card>
              <Statistic
                title="已激活专属群"
                value={data?.active_groups ?? 0}
                prefix={<WechatOutlined />}
                suffix={`/ ${data?.relationships ?? 0}`}
              />
              <Typography.Text type="secondary">
                待激活关系 {data?.pending_groups ?? 0}
              </Typography.Text>
            </Card>
          </Col>
          <Col xs={12} lg={6}>
            <Card>
              <Statistic
                title="待处理任务"
                value={data?.open_tasks ?? 0}
                prefix={<ClockCircleOutlined />}
              />
            </Card>
          </Col>
        </Row>
      </QueryBoundary>

      <Row gutter={[16, 16]}>
        <Col xs={24} lg={14}>
          <Card title="下一步工作" extra={<Tag>P1</Tag>}>
            <Space direction="vertical" size={14} style={{ width: "100%" }}>
              <Typography.Paragraph style={{ margin: 0 }}>
                核对每一个合作关系的企业人员、微信身份和唯一有效群；未通过开户清单的群不会进入自动发送范围。
              </Typography.Paragraph>
              <Space wrap>
                <Button
                  type="primary"
                  onClick={() => navigate("/relationships")}
                >
                  查看企业关系
                </Button>
                <Button onClick={() => navigate("/members")}>
                  维护成员岗位
                </Button>
                <Button onClick={() => navigate("/wechat")}>核对专属群</Button>
              </Space>
            </Space>
          </Card>
        </Col>
        <Col xs={24} lg={10}>
          <Card title="安全边界">
            <Space direction="vertical">
              <Typography.Text>
                企业组织、系统账号、微信身份、群成员与业务授权相互独立。
              </Typography.Text>
              <Typography.Text>
                群名和昵称不作为授权依据；重名或未知身份时停止敏感操作。
              </Typography.Text>
              <Typography.Text>
                写命令保存审计、幂等记录和事务
                Outbox，可追踪但不等于已产生真实外部结果。
              </Typography.Text>
            </Space>
          </Card>
        </Col>
      </Row>
    </Space>
  );
}
