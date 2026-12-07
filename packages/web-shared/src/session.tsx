import { createContext, useContext } from "react";

import type { MeResponse, Workspace } from "./types";

export interface SessionValue {
  me: MeResponse;
  workspace: Workspace;
  membershipId: string;
  hasPermission: (permission: string) => boolean;
  switchWorkspace: (membershipId: string) => void;
  logout: () => Promise<void>;
}

export const SessionContext = createContext<SessionValue | null>(null);

export function useSession(): SessionValue {
  const value = useContext(SessionContext);
  if (!value) {
    throw new Error("useSession 必须在 SessionContext 内使用");
  }
  return value;
}
