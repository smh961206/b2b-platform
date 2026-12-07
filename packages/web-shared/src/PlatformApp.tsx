import { ApiOutlined, SafetyCertificateOutlined } from "@ant-design/icons";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ConfigProvider, Result, Spin, Typography } from "antd";
import { useEffect, useState } from "react";

import "./platform.css";

export type AppKind = "admin" | "supplier" | "customer";

const appNames: Record<AppKind, string> = {
  admin: "运营管理端",
  supplier: "供应商协同端",
  customer: "采购商协同端",
};

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 15_000,
    },
  },
});

export function PlatformApp({ kind }: { kind: AppKind }) {
  const [systemOnline, setSystemOnline] = useState<boolean | null>(null);

  useEffect(() => {
    fetch("/health")
      .then((response) => setSystemOnline(response.ok))
      .catch(() => setSystemOnline(false));
  }, []);

  return (
    <ConfigProvider
      theme={{
        token: {
          colorPrimary: "#1868db",
          borderRadius: 10,
          fontFamily:
            '"PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", Inter, sans-serif',
        },
      }}
    >
      <QueryClientProvider client={queryClient}>
        {systemOnline === null ? (
          <main className="platform-loading" aria-label="系统加载中">
            <Spin size="large" tip="正在检查系统状态" />
          </main>
        ) : systemOnline ? (
          <main className="platform-login">
            <section className="platform-login-intro">
              <div className="platform-brand">
                <span className="platform-brand-mark">B2B</span>
                <span>AI 原生供应链协同</span>
              </div>
              <div>
                <Typography.Title level={1} style={{ color: "white" }}>
                  让每一笔协作
                  <br />
                  都有可信来源。
                </Typography.Title>
                <p>
                  {appNames[kind]}正在初始化。业务事实经过组织、权限、状态和审计校验，
                  微信与网页共享同一套确定性业务流程。
                </p>
              </div>
              <Typography.Text style={{ color: "rgba(255,255,255,.62)" }}>
                P1 基础工程 · 当前外部副作用仅允许 Mock
              </Typography.Text>
            </section>
            <section className="platform-login-panel">
              <Result
                icon={<SafetyCertificateOutlined />}
                title="基础服务已就绪"
                subTitle="登录、组织与权限模块正在完成最后一轮集成。"
                extra={
                  <span>
                    <ApiOutlined /> API 连接正常
                  </span>
                }
              />
            </section>
          </main>
        ) : (
          <main className="platform-loading">
            <Result status="warning" title="无法连接后端服务" subTitle="请确认 API 已启动。" />
          </main>
        )}
      </QueryClientProvider>
    </ConfigProvider>
  );
}

