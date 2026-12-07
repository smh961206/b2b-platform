export interface MeResponse {
  user: {
    id: string;
    login_identifier: string;
    mfa_enabled: boolean;
    last_login_at: string | null;
  };
  workspaces: Workspace[];
  current_membership_id: string;
}

export interface Workspace {
  membership_id: string;
  organization_id: string;
  organization_name: string;
  organization_type: "MERCHANT" | "PARTNER" | string;
  roles: string[];
  permissions: string[];
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  expires_at: string;
  me: MeResponse;
}

export interface DashboardData {
  relationships: number;
  suppliers: number;
  customers: number;
  members: number;
  active_groups: number;
  pending_groups: number;
  open_tasks: number;
}

export interface Organization {
  id: string;
  name: string;
  legal_name: string | null;
  org_type: string;
  status: string;
  is_self: boolean;
  is_relation_bound: boolean;
  relationship_direction: "SUPPLIER" | "CUSTOMER" | null;
  relationship_code: string | null;
}

export interface Relationship {
  id: string;
  code: string;
  direction: "SUPPLIER" | "CUSTOMER";
  status: string;
  merchant_org_id: string;
  merchant_org_name: string;
  partner_org_id: string;
  partner_org_name: string;
  group_count: number;
  active_group_id: string | null;
  active_group_status: string | null;
  version: number;
}

export interface Member {
  id: string;
  org_id: string;
  name: string;
  title: string | null;
  status: string;
  roles: string[];
  has_login: boolean;
  created_at: string;
}

export interface Invitation {
  member_id: string;
  org_id: string;
  login_identifier: string;
  role_codes: string[];
  expires_at: string;
  invitation_token: string | null;
}

export interface WeChatGroup {
  id: string;
  relationship_id: string;
  direction: "SUPPLIER" | "CUSTOMER" | null;
  partner_org_id: string | null;
  partner_org_name: string | null;
  display_name: string;
  provider_group_ref: string | null;
  status: string;
  verified_at: string | null;
  member_count: number;
  verified_binding_count: number;
  active_device_count: number;
  version: number;
}

export interface VerifiedIdentity {
  identity_id: string;
  member_id: string;
  member_name: string;
  org_id: string;
  display_name: string;
  stable_external_id: string | null;
  evidence_level: string;
}

export interface OperationTask {
  id: string;
  type: string;
  status: string;
  priority: number;
  relationship_id: string | null;
  subject_type: string;
  subject_id: string;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface AuditRecord {
  id: string;
  actor_type: string;
  actor_member_id: string | null;
  action: string;
  subject_type: string;
  subject_id: string;
  after: Record<string, unknown> | null;
  reason: string | null;
  trace_id: string;
  occurred_at: string;
}

export interface OutboxRecord {
  event_id: string;
  event_type: string;
  aggregate_type: string;
  aggregate_id: string;
  status: string;
  attempts: number;
  created_at: string;
}
