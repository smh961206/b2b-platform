import {
  ApartmentOutlined,
  AuditOutlined,
  DashboardOutlined,
  LogoutOutlined,
  MenuOutlined,
  SafetyCertificateOutlined,
  TeamOutlined,
  WechatOutlined,
} from "@ant-design/icons";
import {
  Avatar,
  Button,
  Dropdown,
  Grid,
  Layout,
  Menu,
  Space,
  Tag,
  Typography,
} from "antd";
import { Outlet, useLocation, useNavigate } from "react-router-dom";
import type { MenuProps } from "antd";

import { useSession } from "../session";
import type { AppKind } from "../PlatformApp";

const { Header, Sider, Content } = Layout;

const appTitles: Record<AppKind, string> = {
  admin: "运营管理端",
  supplier: "供应商协同端",
  customer: "采购商协同端",
};

export function AppShell({ kind }: { kind: AppKind }) {
  const session = useSession();
  const navigate = useNavigate();
  const location = useLocation();
  const screens = Grid.useBreakpoint();
  const compact = !screens.lg;

  const items: MenuProps["items"] = [
    { key: "/", icon: <DashboardOutlined />, label: "工作台" },
    {
      key: "/relationships",
      icon: <ApartmentOutlined />,
      label: kind === "admin" ? "企业关系" : "合作关系",
    },
    { key: "/members", icon: <TeamOutlined />, label: "成员与岗位" },
    { key: "/wechat", icon: <WechatOutlined />, label: "微信专属群" },
    ...(session.hasPermission("audit.read")
      ? [{ key: "/operations", icon: <AuditOutlined />, label: "任务与审计" }]
      : []),
  ];

  const selectedKey =
    items
      .map((item) => String(item?.key ?? ""))
      .filter((key) => key !== "/" && location.pathname.startsWith(key))
      .sort((a, b) => b.length - a.length)[0] ?? "/";

  const goTo: MenuProps["onClick"] = ({ key }) => navigate(key);
  const workspaceItems: MenuProps["items"] = session.me.workspaces.map(
    (workspace) => ({
      key: workspace.membership_id,
      label: `${workspace.organization_name} · ${workspace.organization_type === "MERCHANT" ? "内部" : "外部"}`,
    }),
  );

  return (
    <Layout className="platform-shell">
      <Sider
        className="platform-desktop-sider"
        width={244}
        theme="light"
        style={{ borderRight: "1px solid #e5e9ef" }}
      >
        <div style={{ padding: "20px 18px 16px" }}>
          <div className="platform-brand">
            <span className="platform-brand-mark">B2B</span>
            <span className="platform-brand-copy">
              <span className="platform-brand-title">{appTitles[kind]}</span>
              <span className="platform-brand-subtitle">供应链智能协同</span>
            </span>
          </div>
        </div>
        <Menu
          mode="inline"
          selectedKeys={[selectedKey]}
          items={items}
          onClick={goTo}
          style={{ borderInlineEnd: 0, paddingInline: 8 }}
        />
        <div
          style={{
            position: "absolute",
            bottom: 20,
            left: 18,
            right: 18,
            padding: 12,
            borderRadius: 10,
            background: "#f3f7fb",
          }}
        >
          <Space size={8}>
            <SafetyCertificateOutlined style={{ color: "#0e9f83" }} />
            <div>
              <Typography.Text
                strong
                style={{ display: "block", fontSize: 12 }}
              >
                安全隔离已启用
              </Typography.Text>
              <Typography.Text type="secondary" style={{ fontSize: 11 }}>
                Mock 外部副作用
              </Typography.Text>
            </div>
          </Space>
        </div>
      </Sider>

      <Layout>
        <Header
          className="platform-header"
          style={{
            height: 64,
            paddingInline: 24,
            background: "white",
            borderBottom: "1px solid #e5e9ef",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
          }}
        >
          <Space>
            {compact ? (
              <span className="platform-brand">
                <span
                  className="platform-brand-mark"
                  style={{ width: 28, height: 28 }}
                >
                  <MenuOutlined />
                </span>
                <strong>{appTitles[kind]}</strong>
              </span>
            ) : null}
            <Tag color="blue" style={{ marginInlineStart: compact ? 0 : 4 }}>
              P1 基础工程
            </Tag>
          </Space>
          <Space size={12}>
            <Dropdown
              menu={{
                items: workspaceItems,
                selectedKeys: [session.membershipId],
                onClick: ({ key }) => session.switchWorkspace(key),
              }}
              trigger={["click"]}
            >
              <Button type="text">{session.workspace.organization_name}</Button>
            </Dropdown>
            <Dropdown
              menu={{
                items: [
                  {
                    key: "logout",
                    icon: <LogoutOutlined />,
                    label: "退出登录",
                    onClick: () => void session.logout(),
                  },
                ],
              }}
              trigger={["click"]}
            >
              <Avatar style={{ background: "#1868db", cursor: "pointer" }}>
                {session.me.user.login_identifier.slice(0, 1).toUpperCase()}
              </Avatar>
            </Dropdown>
          </Space>
        </Header>

        <Content
          className="platform-content"
          style={{ padding: 24, overflow: "auto" }}
        >
          <div className="platform-page">
            <Outlet />
          </div>
        </Content>
      </Layout>

      {compact ? (
        <nav className="platform-mobile-nav" aria-label="移动端主导航">
          <div className="platform-mobile-nav-items">
            {items.map((item) => (
              <button
                key={String(item?.key)}
                type="button"
                className={
                  selectedKey === item?.key
                    ? "platform-mobile-nav-item is-active"
                    : "platform-mobile-nav-item"
                }
                onClick={() => navigate(String(item?.key))}
              >
                {item && "icon" in item ? item.icon : null}
                <span>{item && "label" in item ? item.label : null}</span>
              </button>
            ))}
          </div>
        </nav>
      ) : null}
    </Layout>
  );
}
