"use client";

import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  Briefcase,
  CheckCircle2,
  ExternalLink,
  Search,
  Send,
  Shield,
  ShieldAlert,
  Sparkles,
  Users,
  Wrench,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { whatsappTestSchema, type WhatsAppTestFormValues } from "@/lib/schemas";
import { formatDate, formatINR } from "@/lib/utils";
import type { CollaborationStatus } from "@/types/api";
import { useAuth } from "@/components/providers";
import { Button, Card, Input, Label, StatusBadge, Textarea } from "@/components/ui/primitives";

type AdminTab = "overview" | "users" | "deals" | "system";

export default function AdminPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<AdminTab>("overview");
  const [userSearch, setUserSearch] = useState("");
  const [dealStatus, setDealStatus] = useState<CollaborationStatus | "">("");
  const [actionMsg, setActionMsg] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [waTestFeedback, setWaTestFeedback] = useState<{
    type: "success" | "error";
    text: string;
    waMeUrl?: string;
  } | null>(null);

  const isAdmin = Boolean(user?.is_admin);

  const overviewQuery = useQuery({
    queryKey: ["admin-overview"],
    queryFn: () => api.adminOverview(),
    enabled: isAdmin,
  });

  const usersQuery = useQuery({
    queryKey: ["admin-users", userSearch],
    queryFn: () => api.adminListUsers({ search: userSearch.trim() || undefined, page: 1, page_size: 50 }),
    enabled: isAdmin && tab === "users",
  });

  const dealsQuery = useQuery({
    queryKey: ["admin-deals", dealStatus],
    queryFn: () =>
      api.adminListCollaborations({ status: dealStatus || undefined, page: 1, page_size: 50 }),
    enabled: isAdmin && tab === "deals",
  });

  const updateUserMutation = useMutation({
    mutationFn: ({ userId, body }: { userId: string; body: { is_active?: boolean; is_admin?: boolean } }) =>
      api.adminUpdateUser(userId, body),
    onSuccess: (res) => {
      setActionMsg({ type: "success", text: `Updated ${res.data.email}.` });
      queryClient.invalidateQueries({ queryKey: ["admin-users"] });
      queryClient.invalidateQueries({ queryKey: ["admin-overview"] });
    },
    onError: (err) => {
      setActionMsg({
        type: "error",
        text: err instanceof ApiError ? err.message : "Could not update user.",
      });
    },
  });

  const scanAllMutation = useMutation({
    mutationFn: () => api.adminScanAll(),
    onSuccess: (res) => {
      const s = res.data;
      setActionMsg({
        type: "success",
        text: `Global scan finished: ${s.scanned} deals scanned, ${s.updated} statuses updated, ${s.drafts_created} drafts created (${s.duration_seconds}s).`,
      });
      queryClient.invalidateQueries({ queryKey: ["admin-overview"] });
      queryClient.invalidateQueries({ queryKey: ["admin-deals"] });
    },
    onError: (err) => {
      setActionMsg({
        type: "error",
        text: err instanceof ApiError ? err.message : "Global scan failed.",
      });
    },
  });

  const waTestForm = useForm<WhatsAppTestFormValues>({
    resolver: zodResolver(whatsappTestSchema),
    defaultValues: {
      to_phone: "+91",
      message: "Hi! This is an admin test message from CreatorPay AI.",
    },
  });

  const waTestMutation = useMutation({
    mutationFn: (values: WhatsAppTestFormValues) => api.whatsappTestSend(values),
    onSuccess: (res) => {
      const { delivery_mode, provider_message_id, to_phone, wa_me_url } = res.data;
      setWaTestFeedback({
        type: "success",
        text: `WhatsApp processed via ${delivery_mode} to ${to_phone} (ID: ${provider_message_id}).`,
        waMeUrl: wa_me_url,
      });
    },
    onError: (err) => {
      setWaTestFeedback({
        type: "error",
        text: err instanceof ApiError ? err.message : "Failed to send test WhatsApp message.",
      });
    },
  });

  if (!isAdmin) {
    return (
      <Card className="p-10 text-center">
        <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl border-2 border-ink bg-butter">
          <ShieldAlert className="h-6 w-6 text-ink" />
        </div>
        <h1 className="text-2xl font-extrabold text-ink">Admin access only</h1>
        <p className="mt-2 text-sm text-slate-600">
          This area is restricted to platform administrators.
        </p>
      </Card>
    );
  }

  const metrics = overviewQuery.data?.data.metrics;
  const system = overviewQuery.data?.data.system;
  const users = usersQuery.data?.data || [];
  const deals = dealsQuery.data?.data || [];

  const tabs: Array<{ id: AdminTab; label: string; icon: React.ComponentType<{ className?: string }> }> = [
    { id: "overview", label: "Overview", icon: Activity },
    { id: "users", label: "Creators", icon: Users },
    { id: "deals", label: "All Deals", icon: Briefcase },
    { id: "system", label: "System", icon: Wrench },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="mb-1 inline-flex items-center gap-1.5 rounded-full border-2 border-ink bg-butter px-2.5 py-0.5 text-[11px] font-extrabold uppercase tracking-wider text-ink">
            <Shield className="h-3.5 w-3.5" /> Admin Panel
          </div>
          <h1 className="text-3xl font-extrabold tracking-tight text-ink">Platform control room</h1>
          <p className="text-sm text-slate-600">
            Monitor creators, tracked deals, daily scheduler runs, and backend provider health.
          </p>
        </div>

        <Button onClick={() => scanAllMutation.mutate()} disabled={scanAllMutation.isPending}>
          <Sparkles className="h-4 w-4" />
          {scanAllMutation.isPending ? "Running global scan..." : "Run global daily scan"}
        </Button>
      </div>

      {actionMsg && (
        <div
          className={`rounded-xl border-2 border-ink px-4 py-3 text-xs font-bold shadow-pop-sm ${
            actionMsg.type === "error" ? "bg-rose-100 text-rose-800" : "bg-mint text-ink"
          }`}
        >
          {actionMsg.text}
        </div>
      )}

      {/* Tabs */}
      <div className="flex flex-wrap gap-2">
        {tabs.map((t) => {
          const Icon = t.icon;
          const active = tab === t.id;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id)}
              className={`inline-flex items-center gap-2 rounded-xl border-2 px-4 py-2 font-display text-sm font-extrabold transition-all ${
                active
                  ? "border-ink bg-ink text-paper shadow-pop-orange"
                  : "border-ink/20 bg-white text-ink hover:border-ink"
              }`}
            >
              <Icon className="h-4 w-4" />
              {t.label}
            </button>
          );
        })}
      </div>

      {/* OVERVIEW TAB */}
      {tab === "overview" && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <div className="rounded-2xl border-2 border-ink bg-lilac p-4 shadow-pop">
              <div className="text-[11px] font-extrabold uppercase tracking-wider opacity-70">Creators</div>
              <div className="num mt-2 text-3xl font-medium">{metrics?.total_users ?? "—"}</div>
              <div className="mt-1 text-[11px] font-bold opacity-70">
                {metrics?.active_users ?? 0} active · {metrics?.admin_users ?? 0} admin
              </div>
            </div>

            <div className="rounded-2xl border-2 border-ink bg-skyblue p-4 shadow-pop">
              <div className="text-[11px] font-extrabold uppercase tracking-wider opacity-70">Tracked volume</div>
              <div className="num mt-2 text-2xl font-medium md:text-3xl">
                {metrics ? formatINR(metrics.total_revenue) : "—"}
              </div>
              <div className="mt-1 text-[11px] font-bold opacity-70">
                {metrics?.total_deals ?? 0} deals ({metrics?.paid_deals ?? 0} paid)
              </div>
            </div>

            <div className="rounded-2xl border-2 border-ink bg-mint p-4 shadow-pop">
              <div className="text-[11px] font-extrabold uppercase tracking-wider opacity-70">Collected</div>
              <div className="num mt-2 text-2xl font-medium md:text-3xl">
                {metrics ? formatINR(metrics.paid_amount) : "—"}
              </div>
              <div className="mt-1 text-[11px] font-bold opacity-70">
                {metrics ? formatINR(metrics.pending_amount) : "—"} upcoming
              </div>
            </div>

            <div className="rounded-2xl border-2 border-ink bg-tangerine p-4 text-white shadow-pop">
              <div className="text-[11px] font-extrabold uppercase tracking-wider opacity-80">Overdue</div>
              <div className="num mt-2 text-2xl font-medium md:text-3xl">
                {metrics ? formatINR(metrics.overdue_amount) : "—"}
              </div>
              <div className="mt-1 text-[11px] font-bold opacity-85">
                {metrics?.overdue_deals ?? 0} overdue deals
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
            <Card className="p-5">
              <h2 className="mb-3 text-lg font-extrabold text-ink">Follow-up activity</h2>
              <dl className="space-y-2.5 text-sm">
                <div className="flex justify-between border-b border-ink/10 pb-2">
                  <dt className="text-slate-600">Drafts awaiting creator review</dt>
                  <dd className="num font-bold">{metrics?.followups_draft ?? 0}</dd>
                </div>
                <div className="flex justify-between border-b border-ink/10 pb-2">
                  <dt className="text-slate-600">Messages delivered</dt>
                  <dd className="num font-bold text-emerald-700">{metrics?.followups_sent ?? 0}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-600">Delivery failures</dt>
                  <dd className="num font-bold text-rose-600">{metrics?.followups_failed ?? 0}</dd>
                </div>
              </dl>
            </Card>

            <Card className="p-5">
              <h2 className="mb-3 text-lg font-extrabold text-ink">Backend health snapshot</h2>
              <dl className="space-y-2.5 text-sm">
                <div className="flex items-center justify-between border-b border-ink/10 pb-2">
                  <dt className="text-slate-600">AI Drafting</dt>
                  <dd className="font-bold uppercase">
                    {system?.ai.live_enabled
                      ? `${system.ai.active_provider} (${system.ai.active_model})`
                      : "Template fallback"}
                  </dd>
                </div>
                <div className="flex items-center justify-between border-b border-ink/10 pb-2">
                  <dt className="text-slate-600">Email Delivery</dt>
                  <dd className="font-bold uppercase">{system?.email.active_provider || "—"}</dd>
                </div>
                <div className="flex items-center justify-between border-b border-ink/10 pb-2">
                  <dt className="text-slate-600">Google OAuth + OTP</dt>
                  <dd className="font-bold">{system?.google_auth.enabled ? "Live" : "Dev mode"}</dd>
                </div>
                <div className="flex items-center justify-between">
                  <dt className="text-slate-600">WhatsApp API</dt>
                  <dd className="font-bold uppercase">{system?.whatsapp.active_provider || "—"}</dd>
                </div>
              </dl>
            </Card>
          </div>
        </div>
      )}

      {/* USERS TAB */}
      {tab === "users" && (
        <div className="space-y-4">
          <Card className="p-4">
            <div className="relative max-w-sm">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <Input
                placeholder="Search creator name or email..."
                className="pl-9"
                value={userSearch}
                onChange={(e) => setUserSearch(e.target.value)}
              />
            </div>
          </Card>

          <Card className="overflow-hidden">
            {usersQuery.isLoading ? (
              <div className="p-8 text-center text-sm text-slate-500">Loading creators...</div>
            ) : users.length === 0 ? (
              <div className="p-8 text-center text-sm text-slate-500">No creators found.</div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b-2 border-ink bg-slate-100 text-[11px] font-extrabold uppercase tracking-wider text-slate-600">
                    <tr>
                      <th className="px-4 py-3">Creator</th>
                      <th className="px-4 py-3">Auth</th>
                      <th className="px-4 py-3 text-right">Deals</th>
                      <th className="px-4 py-3 text-right">Tracked</th>
                      <th className="px-4 py-3">Status</th>
                      <th className="px-4 py-3 text-right">Controls</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-ink/10">
                    {users.map((u) => {
                      const isSelf = u.id === user?.id;
                      return (
                        <tr key={u.id} className="hover:bg-slate-50">
                          <td className="px-4 py-3">
                            <div className="flex items-center gap-2 font-bold text-ink">
                              <span>{u.name}</span>
                              {u.is_admin && (
                                <span className="rounded-full border border-ink bg-butter px-2 py-0.5 text-[10px] font-extrabold uppercase">
                                  Admin
                                </span>
                              )}
                            </div>
                            <div className="text-xs text-slate-500">{u.email}</div>
                            {u.upi_id && <div className="text-[11px] text-slate-400">UPI: {u.upi_id}</div>}
                          </td>
                          <td className="px-4 py-3 text-xs">
                            <div className="font-bold capitalize text-ink">{u.auth_provider}</div>
                            <div className="text-slate-500">
                              {u.email_verified ? "Verified" : "Unverified"} · Joined {formatDate(u.created_at)}
                            </div>
                          </td>
                          <td className="num px-4 py-3 text-right font-bold">{u.deal_count}</td>
                          <td className="num px-4 py-3 text-right font-bold">{formatINR(u.total_revenue)}</td>
                          <td className="px-4 py-3">
                            <span
                              className={`inline-flex rounded-full border-2 border-ink px-2.5 py-0.5 text-[11px] font-extrabold uppercase ${
                                u.is_active ? "bg-mint text-ink" : "bg-rose-500 text-white"
                              }`}
                            >
                              {u.is_active ? "Active" : "Disabled"}
                            </span>
                          </td>
                          <td className="px-4 py-3 text-right">
                            {isSelf ? (
                              <span className="text-xs font-bold text-slate-400">You</span>
                            ) : (
                              <div className="flex justify-end gap-2">
                                <Button
                                  size="sm"
                                  variant="outline"
                                  disabled={updateUserMutation.isPending}
                                  onClick={() =>
                                    updateUserMutation.mutate({
                                      userId: u.id,
                                      body: { is_admin: !u.is_admin },
                                    })
                                  }
                                >
                                  {u.is_admin ? "Remove Admin" : "Make Admin"}
                                </Button>
                                <Button
                                  size="sm"
                                  variant={u.is_active ? "danger" : "secondary"}
                                  disabled={updateUserMutation.isPending}
                                  onClick={() =>
                                    updateUserMutation.mutate({
                                      userId: u.id,
                                      body: { is_active: !u.is_active },
                                    })
                                  }
                                >
                                  {u.is_active ? "Disable" : "Activate"}
                                </Button>
                              </div>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>
      )}

      {/* ALL DEALS TAB */}
      {tab === "deals" && (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-1.5">
            {(["", "OVERDUE", "PAYMENT_PENDING", "ACTIVE", "PAID", "CANCELLED"] as Array<CollaborationStatus | "">).map(
              (st) => (
                <button
                  key={st || "ALL"}
                  type="button"
                  onClick={() => setDealStatus(st)}
                  className={`rounded-xl border-2 px-3 py-1.5 text-xs font-extrabold transition-colors ${
                    dealStatus === st
                      ? "border-ink bg-ink text-paper"
                      : "border-ink/20 bg-white text-ink hover:border-ink"
                  }`}
                >
                  {st ? st.replace("_", " ") : "ALL"}
                </button>
              )
            )}
          </div>

          <Card className="overflow-hidden">
            {dealsQuery.isLoading ? (
              <div className="p-8 text-center text-sm text-slate-500">Loading platform deals...</div>
            ) : deals.length === 0 ? (
              <div className="p-8 text-center text-sm text-slate-500">No deals match this filter.</div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b-2 border-ink bg-slate-100 text-[11px] font-extrabold uppercase tracking-wider text-slate-600">
                    <tr>
                      <th className="px-4 py-3">Brand</th>
                      <th className="px-4 py-3">Creator</th>
                      <th className="px-4 py-3 text-right">Amount</th>
                      <th className="px-4 py-3 text-right">Balance</th>
                      <th className="px-4 py-3">Due Date</th>
                      <th className="px-4 py-3">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-ink/10">
                    {deals.map((d) => (
                      <tr key={d.id} className="hover:bg-slate-50">
                        <td className="px-4 py-3">
                          <div className="font-bold text-ink">{d.brand_name}</div>
                          {d.agency_name && <div className="text-xs text-slate-500">via {d.agency_name}</div>}
                        </td>
                        <td className="px-4 py-3">
                          <div className="font-medium text-ink">{d.creator_name}</div>
                          <div className="text-xs text-slate-500">{d.creator_email}</div>
                        </td>
                        <td className="num px-4 py-3 text-right font-bold">{formatINR(d.amount)}</td>
                        <td className="num px-4 py-3 text-right font-bold">{formatINR(d.balance)}</td>
                        <td className="px-4 py-3 text-xs">
                          <div className="font-bold">{formatDate(d.due_date)}</div>
                          {d.overdue_days > 0 && (
                            <div className="font-bold text-tangerine">{d.overdue_days}d overdue</div>
                          )}
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge status={d.status} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>
      )}

      {/* SYSTEM TAB (Admin Only — moved out of user Settings) */}
      {tab === "system" && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
            <Card className="p-5">
              <h2 className="mb-3 text-lg font-extrabold text-ink">AI & Email Providers</h2>
              <dl className="space-y-2.5 text-sm">
                <div className="flex justify-between border-b border-ink/10 pb-2">
                  <dt className="text-slate-600">AI Engine</dt>
                  <dd className="font-bold">
                    {system?.ai.live_enabled ? (
                      <span className="inline-flex items-center gap-1 text-emerald-700">
                        <CheckCircle2 className="h-4 w-4" /> {system.ai.active_provider.toUpperCase()} ({system.ai.active_model})
                      </span>
                    ) : (
                      "Template fallback"
                    )}
                  </dd>
                </div>
                <div className="flex justify-between border-b border-ink/10 pb-2">
                  <dt className="text-slate-600">Email Transport</dt>
                  <dd className="font-bold uppercase">{system?.email.active_provider || "—"}</dd>
                </div>
                <div className="flex justify-between border-b border-ink/10 pb-2">
                  <dt className="text-slate-600">Google Sign-In</dt>
                  <dd className="font-bold">{system?.google_auth.enabled ? "Configured" : "Not set"}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-600">Environment</dt>
                  <dd className="font-mono text-xs font-bold">{system?.environment || "—"}</dd>
                </div>
              </dl>
            </Card>

            <Card className="p-5">
              <h2 className="mb-3 text-lg font-extrabold text-ink">WhatsApp API</h2>
              <dl className="space-y-2.5 text-sm">
                <div className="flex justify-between border-b border-ink/10 pb-2">
                  <dt className="text-slate-600">Active Mode</dt>
                  <dd className="font-bold uppercase">{system?.whatsapp.active_provider || "—"}</dd>
                </div>
                <div className="flex justify-between border-b border-ink/10 pb-2">
                  <dt className="text-slate-600">Meta Cloud API</dt>
                  <dd className="font-bold">{system?.whatsapp.meta_configured ? "Connected" : "Off"}</dd>
                </div>
                <div className="flex justify-between border-b border-ink/10 pb-2">
                  <dt className="text-slate-600">Twilio WhatsApp</dt>
                  <dd className="font-bold">{system?.whatsapp.twilio_configured ? "Connected" : "Off"}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-600">Sender</dt>
                  <dd className="font-mono text-xs">{system?.whatsapp.sender || "wa.me link"}</dd>
                </div>
              </dl>
            </Card>
          </div>

          <Card className="p-6">
            <h2 className="mb-1 text-lg font-extrabold text-ink">Admin WhatsApp test tool</h2>
            <p className="mb-4 text-xs text-slate-500">
              Send a test WhatsApp message when verifying Meta Cloud API or Twilio credentials.
            </p>

            {waTestFeedback && (
              <div
                className={`mb-4 rounded-xl border-2 border-ink px-4 py-3 text-xs font-bold ${
                  waTestFeedback.type === "error" ? "bg-rose-100 text-rose-800" : "bg-mint text-ink"
                }`}
              >
                <p>{waTestFeedback.text}</p>
                {waTestFeedback.waMeUrl && (
                  <a
                    href={waTestFeedback.waMeUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="mt-2 inline-flex items-center gap-1 underline"
                  >
                    <ExternalLink className="h-3.5 w-3.5" /> Open in WhatsApp
                  </a>
                )}
              </div>
            )}

            <form
              onSubmit={waTestForm.handleSubmit((vals) => waTestMutation.mutate(vals))}
              className="grid grid-cols-1 gap-4 md:grid-cols-3"
            >
              <div>
                <Label htmlFor="admin_wa_phone">Recipient Phone</Label>
                <Input id="admin_wa_phone" placeholder="+919876543210" {...waTestForm.register("to_phone")} />
                {waTestForm.formState.errors.to_phone && (
                  <p className="mt-1 text-xs text-rose-600">{waTestForm.formState.errors.to_phone.message}</p>
                )}
              </div>
              <div className="md:col-span-2">
                <Label htmlFor="admin_wa_msg">Message</Label>
                <Textarea id="admin_wa_msg" rows={2} {...waTestForm.register("message")} />
                {waTestForm.formState.errors.message && (
                  <p className="mt-1 text-xs text-rose-600">{waTestForm.formState.errors.message.message}</p>
                )}
              </div>
              <div className="flex justify-end md:col-span-3">
                <Button type="submit" disabled={waTestMutation.isPending}>
                  <Send className="h-4 w-4" />
                  {waTestMutation.isPending ? "Sending..." : "Send Test"}
                </Button>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
}
