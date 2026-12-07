import { Alert, Empty, Skeleton } from "antd";
import type { ReactNode } from "react";

import { ApiError } from "../lib/api";

export function QueryBoundary({
  loading,
  error,
  empty,
  emptyText = "暂无数据",
  children,
}: {
  loading: boolean;
  error: unknown;
  empty?: boolean;
  emptyText?: string;
  children: ReactNode;
}) {
  if (loading) {
    return <Skeleton active paragraph={{ rows: 5 }} />;
  }
  if (error) {
    return (
      <Alert
        type="error"
        showIcon
        message="数据加载失败"
        description={error instanceof ApiError ? error.message : "请稍后重试"}
      />
    );
  }
  if (empty) {
    return <Empty description={emptyText} className="platform-empty-state" />;
  }
  return children;
}

export const statusColor: Record<string, string> = {
  ACTIVE: "success",
  VERIFIED: "success",
  COMPLETED: "success",
  PUBLISHED: "success",
  SENT_VERIFIED: "success",
  OPEN: "processing",
  PENDING: "warning",
  GROUP_PENDING: "warning",
  BIND_PENDING: "warning",
  LEASED: "processing",
  SUSPENDED: "error",
  LEFT: "default",
  UNKNOWN: "error",
  FAILED: "error",
  ARCHIVED: "default",
};
