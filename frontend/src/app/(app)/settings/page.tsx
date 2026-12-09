"use client";

import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery } from "@tanstack/react-query";
import { CheckCircle2, ExternalLink, MessageCircle, Send, ShieldCheck, Wrench } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { whatsappTestSchema, type WhatsAppTestFormValues } from "@/lib/schemas";
import { Button, Card, Input, Label, Textarea } from "@/components/ui/primitives";

export default function SettingsPage() {
  const [sendFeedback, setSendFeedback] = useState<{
    type: "success" | "error";
    text: string;
    waMeUrl?: string;
  } | null>(null);

  const authProvidersQuery = useQuery({
    queryKey: ["auth-providers"],
    queryFn: () => api.authProviders(),
  });

  const waStatusQuery = useQuery({
    queryKey: ["whatsapp-status"],
    queryFn: () => api.whatsappStatus(),
  });

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<WhatsAppTestFormValues>({
    resolver: zodResolver(whatsappTestSchema),
    defaultValues: {
      to_phone: "+91",
      message: "Hi! This is a test payment follow-up message from CreatorPay AI.",
    },
  });

  const testMutation = useMutation({
    mutationFn: (values: WhatsAppTestFormValues) => api.whatsappTestSend(values),
    onSuccess: (res) => {
      const { delivery_mode, provider_message_id, to_phone, wa_me_url } = res.data;
      setSendFeedback({
        type: "success",
        text:
          delivery_mode === "MOCK"
            ? `Simulated WhatsApp send to ${to_phone} (ID: ${provider_message_id}). Add Meta Cloud API or Twilio keys in backend/.env to send directly from the API, or click "Open in WhatsApp" below.`
            : `Live WhatsApp message sent via ${delivery_mode} to ${to_phone} (ID: ${provider_message_id}).`,
        waMeUrl: wa_me_url,
      });
    },
    onError: (err) => {
      setSendFeedback({
        type: "error",
        text: err instanceof ApiError ? err.message : "Failed to send test WhatsApp message.",
      });
    },
  });

  const authInfo = authProvidersQuery.data?.data;
  const waInfo = waStatusQuery.data?.data;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Integrations & Auth</h1>
        <p className="text-sm text-slate-600">
          Inspect live status for Google Sign-In, OTP delivery, and WhatsApp messaging, and send a test WhatsApp message.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Google Auth + OTP Card */}
        <Card className="p-5">
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-5 w-5 text-indigo-600" />
              <h2 className="text-base font-semibold text-slate-900">Google Auth & OTP Security</h2>
            </div>
            <span
              className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                authInfo?.google_enabled
                  ? "bg-emerald-50 text-emerald-700"
                  : "bg-amber-50 text-amber-800"
              }`}
            >
              {authInfo?.google_enabled ? "Google OAuth Live" : "Dev Mode"}
            </span>
          </div>

          <dl className="space-y-2.5 text-sm">
            <div className="flex items-center justify-between border-b border-slate-100 pb-2">
              <dt className="text-slate-500">Google Client ID</dt>
              <dd className="font-medium text-slate-900">
                {authInfo?.google_enabled ? "Configured" : "Not set (Dev Mock active)"}
              </dd>
            </div>
            <div className="flex items-center justify-between border-b border-slate-100 pb-2">
              <dt className="text-slate-500">6-Digit OTP on Google Login</dt>
              <dd className="font-medium text-emerald-700">
                {authInfo?.otp_required_on_google ? "Enforced" : "Optional"}
              </dd>
            </div>
            <div className="flex items-center justify-between">
              <dt className="text-slate-500">Live Email OTP Delivery</dt>
              <dd className="font-medium text-slate-900">
                {authInfo?.email_live_configured ? "Resend / SMTP Active" : "Dev Preview Code"}
              </dd>
            </div>
          </dl>

          <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs text-slate-600">
            <p className="font-semibold text-slate-800">To enable live Google Sign-In & Real OTP Emails:</p>
            <ol className="mt-1.5 list-inside list-decimal space-y-1">
              <li>
                Create an OAuth Web Client ID in Google Cloud Console with authorized origin{" "}
                <code>http://localhost:3000</code> and set <code>GOOGLE_CLIENT_ID</code> in{" "}
                <code>backend/.env</code>.
              </li>
              <li>
                Set <code>RESEND_API_KEY</code> (or <code>SMTP_HOST</code> / <code>SMTP_USER</code> /{" "}
                <code>SMTP_PASSWORD</code> for Gmail SMTP) to email 6-digit OTPs to real inboxes.
              </li>
            </ol>
          </div>
        </Card>

        {/* WhatsApp Status Card */}
        <Card className="p-5">
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <MessageCircle className="h-5 w-5 text-emerald-600" />
              <h2 className="text-base font-semibold text-slate-900">WhatsApp Messaging</h2>
            </div>
            <span
              className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                waInfo?.live_enabled
                  ? "bg-emerald-50 text-emerald-700"
                  : "bg-amber-50 text-amber-800"
              }`}
            >
              {waInfo?.live_enabled ? (
                <>
                  <CheckCircle2 className="h-3.5 w-3.5" /> {waInfo.active_provider.toUpperCase()} Live
                </>
              ) : (
                <>
                  <Wrench className="h-3.5 w-3.5" /> {waInfo?.active_provider === "mock" ? "Dev Mock + wa.me" : "Unconfigured"}
                </>
              )}
            </span>
          </div>

          <dl className="space-y-2.5 text-sm">
            <div className="flex items-center justify-between border-b border-slate-100 pb-2">
              <dt className="text-slate-500">Meta WhatsApp Cloud API</dt>
              <dd className="font-medium text-slate-900">
                {waInfo?.meta_configured ? "Configured" : "Not configured"}
              </dd>
            </div>
            <div className="flex items-center justify-between border-b border-slate-100 pb-2">
              <dt className="text-slate-500">Twilio WhatsApp API</dt>
              <dd className="font-medium text-slate-900">
                {waInfo?.twilio_configured ? "Configured" : "Not configured"}
              </dd>
            </div>
            <div className="flex items-center justify-between">
              <dt className="text-slate-500">Active Sender</dt>
              <dd className="font-mono text-xs text-slate-800">{waInfo?.sender || "wa.me / Dev Mock"}</dd>
            </div>
          </dl>

          <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs text-slate-600">
            <p className="font-semibold text-slate-800">How to send real WhatsApp messages:</p>
            <ul className="mt-1.5 list-inside list-disc space-y-1">
              <li>
                <strong>Option 1 (1-click now):</strong> Click <em>Open in WhatsApp</em> on any WhatsApp draft or test message to launch WhatsApp Web/App pre-filled.
              </li>
              <li>
                <strong>Option 2 (Meta Cloud API — Free tier):</strong> Set <code>META_WHATSAPP_TOKEN</code> and{" "}
                <code>META_WHATSAPP_PHONE_NUMBER_ID</code> in <code>backend/.env</code>.
              </li>
              <li>
                <strong>Option 3 (Twilio Sandbox):</strong> Set <code>TWILIO_ACCOUNT_SID</code> and{" "}
                <code>TWILIO_AUTH_TOKEN</code> in <code>backend/.env</code>.
              </li>
            </ul>
          </div>
        </Card>
      </div>

      {/* Live WhatsApp Test Sender */}
      <Card className="p-6">
        <h2 className="mb-1 text-base font-semibold text-slate-900">Send Test WhatsApp Message</h2>
        <p className="mb-4 text-xs text-slate-500">
          Verify your Meta Cloud API or Twilio credentials, or generate an instant <code>wa.me</code> message link.
        </p>

        {sendFeedback && (
          <div
            className={`mb-4 rounded-lg border px-4 py-3 text-xs ${
              sendFeedback.type === "error"
                ? "border-rose-200 bg-rose-50 text-rose-700"
                : "border-emerald-200 bg-emerald-50 text-emerald-800"
            }`}
          >
            <p>{sendFeedback.text}</p>
            {sendFeedback.waMeUrl && (
              <a
                href={sendFeedback.waMeUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-2 inline-flex items-center gap-1.5 font-semibold text-emerald-700 underline"
              >
                <ExternalLink className="h-3.5 w-3.5" /> Open in WhatsApp now
              </a>
            )}
          </div>
        )}

        <form onSubmit={handleSubmit((vals) => testMutation.mutate(vals))} className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <div>
            <Label htmlFor="wa_phone">Recipient Phone (with country code)</Label>
            <Input id="wa_phone" placeholder="+919876543210" {...register("to_phone")} />
            {errors.to_phone && <p className="mt-1 text-xs text-rose-600">{errors.to_phone.message}</p>}
          </div>

          <div className="md:col-span-2">
            <Label htmlFor="wa_msg">Message Text</Label>
            <Textarea id="wa_msg" rows={2} {...register("message")} />
            {errors.message && <p className="mt-1 text-xs text-rose-600">{errors.message.message}</p>}
          </div>

          <div className="md:col-span-3 flex justify-end">
            <Button type="submit" disabled={testMutation.isPending}>
              <Send className="h-4 w-4" />
              {testMutation.isPending ? "Sending..." : "Send Test WhatsApp"}
            </Button>
          </div>
        </form>
      </Card>
    </div>
  );
}
