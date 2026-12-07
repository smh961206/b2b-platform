import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import { App as AntApp, ConfigProvider, Result, Spin } from "antd";
import { useEffect, useMemo, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { AppShell } from "./components/AppShell";
import { LoginPage } from "./components/LoginPage";
import { ApiError, api } from "./lib/api";
import { DashboardPage } from "./pages/DashboardPage";
import { MembersPage } from "./pages/MembersPage";
import { OperationsPage } from "./pages/OperationsPage";
import { RelationshipsPage } from "./pages/RelationshipsPage";
import { WechatPage } from "./pages/WechatPage";
import "./platform.css";
import { SessionContext } from "./session";
import type { LoginResponse, MeResponse } from "./types";

export type AppKind = "admin" | "supplier" | "customer";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: false,
      staleTime: 15_000,
      refetchOnWindowFocus: false,
    },
  },
});

const appPaths: Record<AppKind, string> = {
  admin: "/admin",
  supplier: "/supplier",
  customer: "/customer",
};

function WorkspaceRoutes({
  kind,
  me,
  membershipId,
  onSwitchWorkspace,
  onLogout,
}: {
  kind: AppKind;
  me: MeResponse;
  membershipId: string;
  onSwitchWorkspace: (membershipId: string) => void;
  onLogout: () => Promise<void>;
}) {
  const workspace =
    me.workspaces.find((item) => item.membership_id === membershipId) ??
    me.workspaces[0];
  const sessionValue = useMemo(
    () =>
      workspace
        ? {
            me,
            workspace,
            membershipId: workspace.membership_id,
            hasPermission: (permission: string) =>
              workspace.permissions.includes(permission),
            switchWorkspace: onSwitchWorkspace,
            logout: onLogout,
          }
        : null,
    [me, workspace, onSwitchWorkspace, onLogout],
  );
  if (!workspace || !sessionValue) {
    return <Result status="403" title="没有有效企业工作空间" />;
  }

  return (
    <SessionContext.Provider value={sessionValue}>
      <BrowserRouter basename={appPaths[kind]}>
        <Routes>
          <Route element={<AppShell kind={kind} />}>
            <Route index element={<DashboardPage />} />
            <Route path="relationships" element={<RelationshipsPage />} />
            <Route path="members" element={<MembersPage />} />
            <Route path="wechat" element={<WechatPage />} />
            {workspace.permissions.includes("audit.read") ? (
              <Route path="operations" element={<OperationsPage />} />
            ) : null}
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </SessionContext.Provider>
  );
}

function PlatformSession({ kind }: { kind: AppKind }) {
  const storageKey = `b2b-${kind}-membership`;
  const [membershipId, setMembershipId] = useState(
    () => window.localStorage.getItem(storageKey) ?? "",
  );

  const meQuery = useQuery({
    queryKey: ["session", kind, membershipId],
    queryFn: () =>
      api.get<MeResponse>("/auth/me", {
        membershipId: membershipId || null,
      }),
  });

  useEffect(() => {
    if (
      meQuery.error instanceof ApiError &&
      meQuery.error.status === 403 &&
      membershipId
    ) {
      window.localStorage.removeItem(storageKey);
      setMembershipId("");
    }
  }, [meQuery.error, membershipId, storageKey]);

  useEffect(() => {
    if (meQuery.data?.current_membership_id) {
      window.localStorage.setItem(
        storageKey,
        meQuery.data.current_membership_id,
      );
      if (!membershipId) {
        setMembershipId(meQuery.data.current_membership_id);
      }
    }
  }, [meQuery.data, membershipId, storageKey]);

  if (meQuery.isPending) {
    return (
      <main className="platform-loading" aria-label="系统加载中">
        <Spin size="large" tip="正在校验登录与会话" />
      </main>
    );
  }

  const unauthenticated =
    meQuery.error instanceof ApiError &&
    (meQuery.error.status === 401 || meQuery.error.status === 403);

  if (unauthenticated && !meQuery.data) {
    return (
      <LoginPage
        kind={kind}
        onLoggedIn={(response: LoginResponse) => {
          const nextMembership = response.me.current_membership_id;
          window.localStorage.setItem(storageKey, nextMembership);
          setMembershipId(nextMembership);
          queryClient.setQueryData(
            ["session", kind, nextMembership],
            response.me,
          );
          void meQuery.refetch();
        }}
      />
    );
  }

  if (meQuery.error || !meQuery.data) {
    return (
      <main className="platform-loading">
        <Result
          status="warning"
          title="无法连接身份服务"
          subTitle={
            meQuery.error instanceof ApiError
              ? meQuery.error.message
              : "请确认 API 已启动后重试。"
          }
        />
      </main>
    );
  }

  const logout = async () => {
    await api.post("/auth/logout", {}, undefined, membershipId);
    window.localStorage.removeItem(storageKey);
    setMembershipId("");
    queryClient.removeQueries({ queryKey: ["session"] });
  };

  return (
    <WorkspaceRoutes
      kind={kind}
      me={meQuery.data}
      membershipId={membershipId || meQuery.data.current_membership_id}
      onSwitchWorkspace={(nextMembershipId: string) => {
        window.localStorage.setItem(storageKey, nextMembershipId);
        setMembershipId(nextMembershipId);
      }}
      onLogout={logout}
    />
  );
}

export function PlatformApp({ kind }: { kind: AppKind }) {
  return (
    <ConfigProvider
      theme={{
        token: {
          colorPrimary: "#1868db",
          colorInfo: "#1868db",
          colorSuccess: "#0e9f83",
          borderRadius: 10,
          fontFamily:
            '"PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", Inter, sans-serif',
        },
        components: {
          Layout: { headerBg: "#ffffff", bodyBg: "#f3f5f7" },
          Card: { borderRadiusLG: 14 },
        },
      }}
    >
      <QueryClientProvider client={queryClient}>
        <AntApp>
          <PlatformSession kind={kind} />
        </AntApp>
      </QueryClientProvider>
    </ConfigProvider>
  );
}
