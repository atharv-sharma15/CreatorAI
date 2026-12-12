import type {
  AdminCollaborationRow,
  AdminOverview,
  AdminUserRow,
  AIStatus,
  ApiErrorPayload,
  ApiFieldError,
  ApiMeta,
  ApiSuccess,
  AuthPayload,
  AuthProvidersConfig,
  Collaboration,
  CollaborationDetail,
  DashboardSummary,
  FollowUp,
  FollowUpChannel,
  FollowUpTier,
  OTPChallengeResponse,
  Payment,
  ScanResult,
  User,
  WhatsAppStatus,
  WhatsAppTestResult,
} from "@/types/api";
import { generateIdempotencyKey } from "./utils";

export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
const TOKEN_KEY = "creatorpay_access_token";

export class ApiError extends Error {
  status: number;
  errorCode: string;
  errors: ApiFieldError[];

  constructor(status: number, errorCode: string, message: string, errors: ApiFieldError[] = []) {
    super(message);
    this.status = status;
    this.errorCode = errorCode;
    this.errors = errors;
  }
}

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) {
    window.localStorage.setItem(TOKEN_KEY, token);
  } else {
    window.localStorage.removeItem(TOKEN_KEY);
  }
}

async function request<T>(
  path: string,
  options: RequestInit & { skipAuth?: boolean } = {}
): Promise<ApiSuccess<T>> {
  const { skipAuth, headers: extraHeaders, ...rest } = options;
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(extraHeaders as Record<string, string> | undefined),
  };

  if (!skipAuth) {
    const token = getStoredToken();
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...rest,
    headers,
  });

  let payload: ApiSuccess<T> | ApiErrorPayload | null = null;
  try {
    payload = await res.json();
  } catch {
    throw new ApiError(res.status, "INTERNAL_SERVER_ERROR", "Unexpected server response.");
  }

  if (!res.ok || !payload || !payload.success) {
    const errPayload = payload as ApiErrorPayload | null;
    if (res.status === 401 && !skipAuth && typeof window !== "undefined") {
      setStoredToken(null);
    }
    throw new ApiError(
      res.status,
      errPayload?.error_code || "INTERNAL_SERVER_ERROR",
      errPayload?.message || "Request failed.",
      errPayload?.errors || []
    );
  }

  return payload;
}

export const api = {
  // Auth
  authProviders: () => request<AuthProvidersConfig>("/auth/providers", { skipAuth: true }),

  register: (body: { name: string; email: string; password: string }) =>
    request<AuthPayload>("/auth/register", { method: "POST", body: JSON.stringify(body), skipAuth: true }),

  login: (body: { email: string; password: string }) =>
    request<AuthPayload>("/auth/login", { method: "POST", body: JSON.stringify(body), skipAuth: true }),

  googleLogin: (body: { id_token?: string; dev_email?: string; dev_name?: string }) =>
    request<OTPChallengeResponse | AuthPayload>("/auth/google", {
      method: "POST",
      body: JSON.stringify(body),
      skipAuth: true,
    }),

  exchangeGoogleHandoff: (ticket: string) =>
    request<OTPChallengeResponse | AuthPayload>("/auth/google/handoff", {
      method: "POST",
      body: JSON.stringify({ ticket }),
      skipAuth: true,
    }),

  requestOtp: (body: { email: string; name?: string; channel?: "EMAIL" | "WHATSAPP"; phone?: string }) =>
    request<OTPChallengeResponse>("/auth/otp/request", {
      method: "POST",
      body: JSON.stringify(body),
      skipAuth: true,
    }),

  resendOtp: (challengeId: string) =>
    request<OTPChallengeResponse>("/auth/otp/resend", {
      method: "POST",
      body: JSON.stringify({ challenge_id: challengeId }),
      skipAuth: true,
    }),

  verifyOtp: (challengeId: string, otp: string) =>
    request<AuthPayload>("/auth/otp/verify", {
      method: "POST",
      body: JSON.stringify({ challenge_id: challengeId, otp }),
      skipAuth: true,
    }),

  me: () => request<User>("/auth/me"),

  updateProfile: (body: { name?: string; phone?: string | null; upi_id?: string | null }) =>
    request<User>("/auth/me", { method: "PUT", body: JSON.stringify(body) }),

  getGmailConnectUrl: () => request<{ connect_url: string }>("/auth/gmail/connect-url"),

  disconnectGmail: () => request<User>("/auth/gmail/disconnect", { method: "DELETE" }),

  connectPersonalSmtp: (body: {
    smtp_host: string;
    smtp_port: number;
    smtp_user: string;
    smtp_password: string;
  }) => request<User>("/auth/email-sender", { method: "PUT", body: JSON.stringify(body) }),

  disconnectPersonalSmtp: () => request<User>("/auth/email-sender", { method: "DELETE" }),

  // Admin
  adminOverview: () => request<AdminOverview>("/admin/overview"),

  adminListUsers: (params?: { search?: string; page?: number; page_size?: number }) => {
    const qs = new URLSearchParams();
    if (params?.search) qs.set("search", params.search);
    if (params?.page) qs.set("page", String(params.page));
    if (params?.page_size) qs.set("page_size", String(params.page_size));
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<AdminUserRow[]>(`/admin/users${suffix}`) as Promise<
      ApiSuccess<AdminUserRow[]> & { meta: ApiMeta }
    >;
  },

  adminUpdateUser: (userId: string, body: { is_active?: boolean; is_admin?: boolean }) =>
    request<{ id: string; name: string; email: string; is_admin: boolean; is_active: boolean }>(
      `/admin/users/${userId}`,
      { method: "PATCH", body: JSON.stringify(body) }
    ),

  adminListCollaborations: (params?: { status?: string; page?: number; page_size?: number }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.set("status", params.status);
    if (params?.page) qs.set("page", String(params.page));
    if (params?.page_size) qs.set("page_size", String(params.page_size));
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<AdminCollaborationRow[]>(`/admin/collaborations${suffix}`) as Promise<
      ApiSuccess<AdminCollaborationRow[]> & { meta: ApiMeta }
    >;
  },

  adminScanAll: () => request<ScanResult>("/admin/scan-all", { method: "POST" }),

  // Integrations
  aiStatus: () => request<AIStatus>("/integrations/ai/status"),

  whatsappStatus: () => request<WhatsAppStatus>("/integrations/whatsapp/status"),

  whatsappTestSend: (body: { to_phone: string; message: string }) =>
    request<WhatsAppTestResult>("/integrations/whatsapp/test", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  // Dashboard
  getDashboard: () => request<DashboardSummary>("/dashboard"),

  // Collaborations
  listCollaborations: (params?: {
    page?: number;
    page_size?: number;
    status?: string;
    search?: string;
    sort?: string;
  }) => {
    const qs = new URLSearchParams();
    if (params?.page) qs.set("page", String(params.page));
    if (params?.page_size) qs.set("page_size", String(params.page_size));
    if (params?.status) qs.set("status", params.status);
    if (params?.search) qs.set("search", params.search);
    if (params?.sort) qs.set("sort", params.sort);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<Collaboration[]>(`/collaborations${suffix}`) as Promise<
      ApiSuccess<Collaboration[]> & { meta: ApiMeta }
    >;
  },

  getCollaboration: (id: string) => request<CollaborationDetail>(`/collaborations/${id}`),

  createCollaboration: (body: {
    brand_name: string;
    agency_name?: string | null;
    contact_person: string;
    contact_email?: string | null;
    contact_phone?: string | null;
    amount: number;
    currency?: string;
    due_date: string;
    notes?: string | null;
  }) => request<Collaboration>("/collaborations", { method: "POST", body: JSON.stringify(body) }),

  updateCollaboration: (
    id: string,
    body: Partial<{
      brand_name: string;
      agency_name: string | null;
      contact_person: string;
      contact_email: string | null;
      contact_phone: string | null;
      amount: number;
      due_date: string;
      notes: string | null;
      status: "ACTIVE" | "CANCELLED";
    }>
  ) => request<Collaboration>(`/collaborations/${id}`, { method: "PUT", body: JSON.stringify(body) }),

  deleteCollaboration: (id: string) =>
    request<{ id: string }>(`/collaborations/${id}`, { method: "DELETE" }),

  // Payments
  recordPayment: (
    collaborationId: string,
    body: { amount: number; paid_date?: string; reference?: string | null }
  ) =>
    request<{
      payment: Payment;
      collaboration: { id: string; amount: number; paid_amount: number; balance: number; status: string };
    }>(`/collaborations/${collaborationId}/payments`, {
      method: "POST",
      body: JSON.stringify(body),
    }),

  reversePayment: (paymentId: string) =>
    request<{ id: string; status: string; collaboration_id: string; collaboration_status: string }>(
      `/payments/${paymentId}`,
      { method: "DELETE" }
    ),

  // Follow-ups
  listFollowUps: (params?: {
    status?: string;
    channel?: string;
    tier?: string;
    collaboration_id?: string;
    page?: number;
    page_size?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.set("status", params.status);
    if (params?.channel) qs.set("channel", params.channel);
    if (params?.tier) qs.set("tier", params.tier);
    if (params?.collaboration_id) qs.set("collaboration_id", params.collaboration_id);
    if (params?.page) qs.set("page", String(params.page));
    if (params?.page_size) qs.set("page_size", String(params.page_size));
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<FollowUp[]>(`/followups${suffix}`);
  },

  generateFollowUp: (body: {
    collaboration_id: string;
    channel: FollowUpChannel;
    tier?: FollowUpTier;
  }) =>
    request<FollowUp>("/followups/generate", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  scanFollowUps: () =>
    request<ScanResult>("/followups/scan", {
      method: "POST",
    }),

  regenerateFollowUp: (id: string) =>
    request<FollowUp>(`/followups/${id}/regenerate`, {
      method: "POST",
    }),

  editFollowUp: (id: string, body: { subject?: string | null; edited_message?: string }) =>
    request<FollowUp>(`/followups/${id}`, {
      method: "PUT",
      body: JSON.stringify(body),
    }),

  sendEmail: (id: string, idempotencyKey: string = generateIdempotencyKey()) =>
    request<{
      id: string;
      status: string;
      channel: string;
      sender_mode?: "GMAIL_OAUTH" | "PERSONAL_SMTP" | "PLATFORM_REPLY_TO" | "MOCK";
      sent_from?: string;
      provider_message_id: string;
      sent_at: string;
    }>(
      `/followups/${id}/send-email`,
      {
        method: "POST",
        headers: { "Idempotency-Key": idempotencyKey },
      }
    ),

  sendWhatsApp: (id: string, idempotencyKey: string = generateIdempotencyKey()) =>
    request<{
      id: string;
      status: string;
      channel: string;
      delivery_mode?: "META" | "TWILIO" | "MOCK";
      provider_message_id: string;
      wa_me_url?: string;
      sent_at: string;
    }>(`/followups/${id}/send-whatsapp`, {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
    }),

  discardFollowUp: (id: string) =>
    request<{ id: string; status: string }>(`/followups/${id}/discard`, {
      method: "POST",
    }),
};
