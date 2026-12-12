export type CollaborationStatus = "ACTIVE" | "PAYMENT_PENDING" | "OVERDUE" | "PAID" | "CANCELLED";
export type FollowUpChannel = "EMAIL" | "WHATSAPP";
export type FollowUpTier = "DUE_SOON" | "SOFT" | "FIRM" | "ESCALATION" | "FINAL";
export type FollowUpStatus = "DRAFT" | "SENT" | "DISCARDED" | "FAILED";

export interface ApiMeta {
  page: number;
  page_size: number;
  total_items: number;
  total_pages: number;
}

export interface ApiSuccess<T> {
  success: true;
  message: string;
  data: T;
  meta?: ApiMeta;
}

export interface ApiFieldError {
  field: string;
  message: string;
}

export interface ApiErrorPayload {
  success: false;
  error_code: string;
  message: string;
  errors: ApiFieldError[];
}

export interface User {
  id: string;
  name: string;
  email: string;
  auth_provider?: string;
  avatar_url?: string | null;
  email_verified?: boolean;
  is_admin?: boolean;
  is_active?: boolean;
  phone?: string | null;
  upi_id?: string | null;
  email_sender_mode?: "gmail_oauth" | "personal_smtp" | "platform_reply_to";
  connected_sender_email?: string | null;
  gmail_oauth_available?: boolean;
  created_at?: string;
}

export interface AuthPayload {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
  otp_required?: boolean;
}

export interface AuthProvidersConfig {
  google_enabled: boolean;
  google_oauth_unified?: boolean;
  google_client_id: string | null;
  otp_required_on_google: boolean;
  email_live_configured?: boolean;
  dev_mock_enabled: boolean;
}

export interface OTPChallengeResponse {
  otp_required: true;
  challenge_id: string;
  email: string;
  masked_target: string;
  delivery_channel: "EMAIL" | "WHATSAPP";
  delivery_mode: "LIVE" | "META" | "TWILIO" | "MOCK";
  expires_in: number;
  resend_cooldown: number;
  dev_otp?: string;
  user_preview?: {
    name: string;
    email: string;
    avatar_url?: string | null;
  };
}

export interface WhatsAppStatus {
  active_provider: "meta" | "twilio" | "mock" | "unconfigured";
  live_enabled: boolean;
  meta_configured: boolean;
  twilio_configured: boolean;
  sender: string | null;
  dev_mock_enabled: boolean;
}

export interface WhatsAppTestResult {
  provider_message_id: string;
  delivery_mode: "META" | "TWILIO" | "MOCK";
  to_phone: string;
  wa_me_url: string;
}

export interface AIStatus {
  active_provider: "anthropic" | "openai" | "gemini" | "template_fallback";
  live_enabled: boolean;
  active_model: string | null;
  anthropic_configured: boolean;
  openai_configured: boolean;
  gemini_configured: boolean;
}

export interface ScanResult {
  scanned: number;
  updated: number;
  drafts_created: number;
  errors: number;
  duration_seconds: number;
}

export interface AdminOverview {
  metrics: {
    total_users: number;
    active_users: number;
    admin_users: number;
    total_deals: number;
    overdue_deals: number;
    paid_deals: number;
    total_revenue: number;
    paid_amount: number;
    pending_amount: number;
    overdue_amount: number;
    followups_draft: number;
    followups_sent: number;
    followups_failed: number;
  };
  system: {
    environment: string;
    ai: AIStatus;
    whatsapp: WhatsAppStatus;
    email: {
      active_provider: string;
      live_enabled: boolean;
    };
    google_auth: {
      enabled: boolean;
      otp_required: boolean;
    };
  };
}

export interface AdminUserRow {
  id: string;
  name: string;
  email: string;
  phone: string | null;
  upi_id: string | null;
  auth_provider: string;
  email_verified: boolean;
  is_admin: boolean;
  is_active: boolean;
  deal_count: number;
  total_revenue: number;
  paid_amount: number;
  created_at: string;
}

export interface AdminCollaborationRow {
  id: string;
  brand_name: string;
  agency_name: string | null;
  creator_name: string;
  creator_email: string | null;
  amount: number;
  paid_amount: number;
  balance: number;
  due_date: string;
  status: CollaborationStatus;
  overdue_days: number;
  created_at: string;
}

export interface DashboardSummary {
  total_revenue: number;
  pending_amount: number;
  overdue_amount: number;
  paid_amount: number;
}

export interface Payment {
  id: string;
  collaboration_id?: string;
  amount: number;
  status: "PAID" | "REVERSED";
  paid_date: string;
  reference: string | null;
  created_at: string;
}

export interface FollowUp {
  id: string;
  collaboration_id: string;
  brand_name?: string | null;
  contact_person?: string | null;
  contact_email?: string | null;
  contact_phone?: string | null;
  wa_me_url?: string | null;
  channel: FollowUpChannel;
  tier: FollowUpTier;
  subject: string | null;
  generated_message: string;
  edited_message: string | null;
  status: FollowUpStatus;
  provider_message_id: string | null;
  error_message: string | null;
  fallback_used?: boolean;
  sent_at: string | null;
  created_at: string;
  updated_at?: string;
}

export interface Collaboration {
  id: string;
  brand_name: string;
  agency_name: string | null;
  contact_person: string;
  contact_email: string | null;
  contact_phone: string | null;
  amount: number;
  currency: string;
  paid_amount: number;
  balance: number;
  due_date: string;
  status: CollaborationStatus;
  overdue_days: number;
  followup_count?: number;
  notes?: string | null;
  created_at: string;
}

export interface CollaborationDetail extends Collaboration {
  payments: Payment[];
  followups: FollowUp[];
}
