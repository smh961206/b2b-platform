import {
  LockOutlined,
  SafetyCertificateOutlined,
  UserOutlined,
} from "@ant-design/icons";
import { useMutation } from "@tanstack/react-query";
import { Alert, Button, Form, Input, Space, Typography } from "antd";
import { useState } from "react";

import { api, ApiError } from "../lib/api";
import type { AppKind } from "../PlatformApp";
import type { LoginResponse } from "../types";

const copy: Record<
  AppKind,
  { title: string; subtitle: string; account: string }
> = {
  admin: {
    title: "内部运营工作台",
    subtitle: "组织、权限、企业关系与微信协同统一管理。",
    account: "admin@demo.local",
  },
  supplier: {
    title: "供应商协同门户",
    subtitle: "仅显示当前供应商企业的合作、成员与业务群。",
    account: "supplier@demo.local",
  },
  customer: {
    title: "采购商协同门户",
    subtitle: "仅显示当前采购商企业的合作、成员与业务群。",
    account: "customer@demo.local",
  },
};

interface LoginValues {
  login_identifier: string;
  password: string;
}

export function LoginPage({
  kind,
  onLoggedIn,
}: {
  kind: AppKind;
  onLoggedIn: (response: LoginResponse) => void;
}) {
  const [form] = Form.useForm<LoginValues>();
  const [error, setError] = useState<string | null>(null);
  const text = copy[kind];
  const mutation = useMutation({
    mutationFn: (values: LoginValues) =>
      api.post<LoginResponse>("/auth/login", values),
    onSuccess: onLoggedIn,
    onError: (reason) => {
      setError(
        reason instanceof ApiError ? reason.message : "登录失败，请稍后重试",
      );
    },
  });

  return (
    <main className="platform-login">
      <section className="platform-login-intro">
        <div className="platform-brand">
          <span className="platform-brand-mark">B2B</span>
          <span>AI 原生供应链协同</span>
        </div>
        <div>
          <Typography.Title level={1} style={{ color: "white" }}>
            让每一次业务协同，
            <br />
            都有可信事实来源。
          </Typography.Title>
          <p>
            企业、微信身份和群成员严格分离；所有敏感操作由服务端权限上下文校验。
            网页与微信未来共享同一订单和审计链，不形成两套事实。
          </p>
        </div>
        <Typography.Text style={{ color: "rgba(255,255,255,.62)" }}>
          P1 基础工程 · Mock 外部副作用隔离
        </Typography.Text>
      </section>

      <section className="platform-login-panel" aria-labelledby="login-title">
        <Space direction="vertical" size={6} style={{ marginBottom: 28 }}>
          <span className="platform-brand-mark">
            <SafetyCertificateOutlined />
          </span>
          <Typography.Title id="login-title" level={2} style={{ margin: 0 }}>
            {text.title}
          </Typography.Title>
          <Typography.Text type="secondary">{text.subtitle}</Typography.Text>
        </Space>

        {error ? (
          <Alert
            type="error"
            showIcon
            message={error}
            closable
            onClose={() => setError(null)}
            style={{ marginBottom: 18 }}
          />
        ) : null}

        <Form
          form={form}
          layout="vertical"
          requiredMark={false}
          onFinish={(values) => {
            setError(null);
            mutation.mutate(values);
          }}
          initialValues={{ login_identifier: text.account }}
        >
          <Form.Item
            name="login_identifier"
            label="登录账号"
            rules={[{ required: true, message: "请输入登录账号" }]}
          >
            <Input
              autoComplete="username"
              prefix={<UserOutlined />}
              placeholder="name@example.com"
              size="large"
            />
          </Form.Item>
          <Form.Item
            name="password"
            label="密码"
            rules={[{ required: true, message: "请输入密码" }]}
          >
            <Input.Password
              autoComplete="current-password"
              prefix={<LockOutlined />}
              placeholder="至少 8 位"
              size="large"
            />
          </Form.Item>
          <Button
            type="primary"
            htmlType="submit"
            block
            size="large"
            loading={mutation.isPending}
          >
            进入协同端
          </Button>
        </Form>

        <div style={{ marginTop: 24 }}>
          <Typography.Text type="secondary">
            合成演示账号：{text.account} / DemoPass123!
          </Typography.Text>
          <br />
          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            当前环境不会向真实微信群发送消息，也不会执行真实付款。
          </Typography.Text>
        </div>
      </section>
    </main>
  );
}
