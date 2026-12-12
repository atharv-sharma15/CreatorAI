"use client";

import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation } from "@tanstack/react-query";
import { BadgeCheck, Check, Mail, Phone, Send, Unplug, Wallet } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { profileSchema, type ProfileFormValues } from "@/lib/schemas";
import { useAuth } from "@/components/providers";
import { Button, Card, Input, Label } from "@/components/ui/primitives";

export default function AccountPage() {
  const { user, updateUser } = useAuth();
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [senderFeedback, setSenderFeedback] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [showSmtpForm, setShowSmtpForm] = useState(false);
  const [smtpHost, setSmtpHost] = useState("smtp.gmail.com");
  const [smtpPort, setSmtpPort] = useState("587");
  const [smtpUser, setSmtpUser] = useState(user?.email || "");
  const [smtpPassword, setSmtpPassword] = useState("");
  const [connectingGmail, setConnectingGmail] = useState(false);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isDirty },
  } = useForm<ProfileFormValues>({
    resolver: zodResolver(profileSchema),
    defaultValues: {
      name: user?.name || "",
      phone: user?.phone || "",
      upi_id: user?.upi_id || "",
    },
  });

  useEffect(() => {
    if (user) {
      reset({
        name: user.name,
        phone: user.phone || "",
        upi_id: user.upi_id || "",
      });
      setSmtpUser((prev) => prev || user.email);
    }
  }, [user, reset]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const params = new URLSearchParams(window.location.search);
    const gmailParam = params.get("gmail");
    if (gmailParam === "connected") {
      setSenderFeedback({
        type: "success",
        text: "Your Gmail account is connected! Follow-up emails will now be sent directly from your Gmail.",
      });
      api
        .me()
        .then((res) => updateUser(res.data))
        .catch(() => {});
      window.history.replaceState({}, "", "/settings");
    } else if (gmailParam === "error") {
      setSenderFeedback({
        type: "error",
        text: "Could not complete Gmail connection. Please try again.",
      });
      window.history.replaceState({}, "", "/settings");
    }
  }, [updateUser]);

  const mutation = useMutation({
    mutationFn: (values: ProfileFormValues) =>
      api.updateProfile({
        name: values.name,
        phone: values.phone || null,
        upi_id: values.upi_id || null,
      }),
    onSuccess: (res) => {
      updateUser(res.data);
      setFeedback({ type: "success", text: "Profile saved." });
    },
    onError: (err) => {
      setFeedback({
        type: "error",
        text: err instanceof ApiError ? err.message : "Could not save profile.",
      });
    },
  });

  const handleConnectGmail = async () => {
    setSenderFeedback(null);
    setConnectingGmail(true);
    try {
      const res = await api.getGmailConnectUrl();
      window.location.href = res.data.connect_url;
    } catch (err) {
      setSenderFeedback({
        type: "error",
        text: err instanceof ApiError ? err.message : "Could not start Gmail connection.",
      });
      setConnectingGmail(false);
    }
  };

  const disconnectGmailMutation = useMutation({
    mutationFn: () => api.disconnectGmail(),
    onSuccess: (res) => {
      updateUser(res.data);
      setSenderFeedback({ type: "success", text: "Gmail disconnected." });
    },
    onError: (err) => {
      setSenderFeedback({
        type: "error",
        text: err instanceof ApiError ? err.message : "Could not disconnect Gmail.",
      });
    },
  });

  const connectSmtpMutation = useMutation({
    mutationFn: () =>
      api.connectPersonalSmtp({
        smtp_host: smtpHost.trim(),
        smtp_port: Number(smtpPort) || 587,
        smtp_user: smtpUser.trim(),
        smtp_password: smtpPassword,
      }),
    onSuccess: (res) => {
      updateUser(res.data);
      setSmtpPassword("");
      setShowSmtpForm(false);
      setSenderFeedback({
        type: "success",
        text: `Connected ${res.data.connected_sender_email}! Follow-up emails will now send directly from your email.`,
      });
    },
    onError: (err) => {
      setSenderFeedback({
        type: "error",
        text: err instanceof ApiError ? err.message : "Could not verify your email credentials.",
      });
    },
  });

  const disconnectSmtpMutation = useMutation({
    mutationFn: () => api.disconnectPersonalSmtp(),
    onSuccess: (res) => {
      updateUser(res.data);
      setSenderFeedback({ type: "success", text: "Personal email disconnected." });
    },
    onError: (err) => {
      setSenderFeedback({
        type: "error",
        text: err instanceof ApiError ? err.message : "Could not disconnect personal email.",
      });
    },
  });

  if (!user) return null;

  const senderMode = user.email_sender_mode || "platform_reply_to";

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-extrabold tracking-tight text-ink">Your account</h1>
        <p className="mt-1 text-sm text-slate-600">
          Manage your creator profile, UPI payout details, and which email sends your brand follow-ups.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Profile Form */}
        <Card className="p-6 lg:col-span-2">
          <h2 className="mb-1 text-xl font-extrabold text-ink">Creator profile & payout details</h2>
          <p className="mb-5 text-xs text-slate-500">
            Your display name signs off your payment nudges. Adding your UPI ID lets drafts optionally include where to pay.
          </p>

          {feedback && (
            <div
              className={`mb-4 rounded-xl border-2 px-3.5 py-2.5 text-xs font-bold ${
                feedback.type === "error"
                  ? "border-ink bg-rose-100 text-rose-800"
                  : "border-ink bg-mint text-ink"
              }`}
            >
              {feedback.text}
            </div>
          )}

          <form onSubmit={handleSubmit((vals) => mutation.mutate(vals))} className="space-y-4">
            <div>
              <Label htmlFor="profile_name">Display Name</Label>
              <Input id="profile_name" placeholder="Priya Sharma" {...register("name")} />
              {errors.name && <p className="mt-1 text-xs font-medium text-rose-600">{errors.name.message}</p>}
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <Label htmlFor="profile_phone">Phone / WhatsApp (optional)</Label>
                <div className="relative">
                  <Phone className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                  <Input
                    id="profile_phone"
                    className="pl-9"
                    placeholder="+919876543210"
                    {...register("phone")}
                  />
                </div>
                {errors.phone && <p className="mt-1 text-xs font-medium text-rose-600">{errors.phone.message}</p>}
              </div>

              <div>
                <Label htmlFor="profile_upi">UPI ID (optional)</Label>
                <div className="relative">
                  <Wallet className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                  <Input
                    id="profile_upi"
                    className="pl-9"
                    placeholder="priya@okicici"
                    {...register("upi_id")}
                  />
                </div>
                {errors.upi_id && <p className="mt-1 text-xs font-medium text-rose-600">{errors.upi_id.message}</p>}
              </div>
            </div>

            <div className="flex justify-end pt-2">
              <Button type="submit" disabled={mutation.isPending || !isDirty}>
                <Check className="h-4 w-4" />
                {mutation.isPending ? "Saving..." : "Save changes"}
              </Button>
            </div>
          </form>
        </Card>

        {/* Sign-in & Security Summary */}
        <Card className="p-6">
          <h2 className="mb-4 text-xl font-extrabold text-ink">Sign-in & security</h2>
          <dl className="space-y-3.5 text-sm">
            <div className="rounded-xl border-2 border-ink/10 bg-slate-50 p-3">
              <dt className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-slate-500">
                <Mail className="h-3.5 w-3.5" /> Email address
              </dt>
              <dd className="mt-1 break-all font-bold text-ink">{user.email}</dd>
            </div>

            <div className="flex items-center justify-between border-b border-ink/10 pb-2.5">
              <dt className="text-xs font-bold uppercase tracking-wider text-slate-500">Verification</dt>
              <dd>
                {user.email_verified ? (
                  <span className="inline-flex items-center gap-1 rounded-full border-2 border-ink bg-mint px-2.5 py-0.5 text-[11px] font-extrabold text-ink">
                    <BadgeCheck className="h-3.5 w-3.5" /> Verified
                  </span>
                ) : (
                  <span className="inline-flex items-center rounded-full border-2 border-ink bg-butter px-2.5 py-0.5 text-[11px] font-extrabold text-ink">
                    Unverified
                  </span>
                )}
              </dd>
            </div>

            <div className="flex items-center justify-between">
              <dt className="text-xs font-bold uppercase tracking-wider text-slate-500">Login method</dt>
              <dd className="rounded-lg border-2 border-ink/20 bg-white px-2.5 py-0.5 text-xs font-bold capitalize text-ink">
                {user.auth_provider === "google"
                  ? "Google + OTP"
                  : user.auth_provider === "otp"
                  ? "Email OTP"
                  : "Email & Password"}
              </dd>
            </div>
          </dl>
        </Card>
      </div>

      {/* Outgoing Follow-Up Email Sender */}
      <Card className="p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h2 className="flex items-center gap-2 text-xl font-extrabold text-ink">
              <Send className="h-5 w-5 text-tangerine" /> Outgoing email
            </h2>
            <p className="mt-1 max-w-2xl text-xs text-slate-600">
              {senderMode === "gmail_oauth" || senderMode === "personal_smtp"
                ? `Payment nudges go out directly from ${user.connected_sender_email} and replies come straight to your inbox.`
                : `Replies to your payment nudges go directly to ${user.email}. Sign in with Google to send straight from your Gmail automatically.`}
            </p>
          </div>

          <span
            className={`inline-flex items-center rounded-full border-2 border-ink px-3 py-1 text-[11px] font-extrabold uppercase ${
              senderMode === "gmail_oauth" || senderMode === "personal_smtp"
                ? "bg-mint text-ink"
                : "bg-skyblue text-ink"
            }`}
          >
            {senderMode === "gmail_oauth" || senderMode === "personal_smtp"
              ? `Sending from ${user.connected_sender_email}`
              : `Replies to ${user.email}`}
          </span>
        </div>

        {senderFeedback && (
          <div
            className={`mt-4 rounded-xl border-2 border-ink px-3.5 py-2.5 text-xs font-bold ${
              senderFeedback.type === "error" ? "bg-rose-100 text-rose-800" : "bg-mint text-ink"
            }`}
          >
            {senderFeedback.text}
          </div>
        )}

        <div className="mt-5 flex flex-wrap gap-3">
          {senderMode === "gmail_oauth" ? (
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={disconnectGmailMutation.isPending}
              onClick={() => disconnectGmailMutation.mutate()}
            >
              <Unplug className="h-4 w-4" />
              {disconnectGmailMutation.isPending ? "Disconnecting..." : "Disconnect Gmail"}
            </Button>
          ) : (
            user.gmail_oauth_available && (
              <Button type="button" size="sm" onClick={handleConnectGmail} disabled={connectingGmail}>
                <Mail className="h-4 w-4" />
                {connectingGmail ? "Opening Google..." : "Connect my Gmail (1-click)"}
              </Button>
            )
          )}

          {senderMode === "personal_smtp" ? (
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={disconnectSmtpMutation.isPending}
              onClick={() => disconnectSmtpMutation.mutate()}
            >
              <Unplug className="h-4 w-4" />
              {disconnectSmtpMutation.isPending ? "Disconnecting..." : "Disconnect Personal Email"}
            </Button>
          ) : (
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setShowSmtpForm((v) => !v)}
            >
              <Mail className="h-4 w-4" />
              {showSmtpForm ? "Hide App Password form" : "Connect via Email & App Password"}
            </Button>
          )}
        </div>

        {showSmtpForm && senderMode !== "personal_smtp" && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              setSenderFeedback(null);
              connectSmtpMutation.mutate();
            }}
            className="mt-5 space-y-4 rounded-2xl border-2 border-ink/15 bg-slate-50 p-4"
          >
            <p className="text-xs text-slate-600">
              Works with Gmail (use a 16-character Google App Password), Outlook, or Zoho Mail. Your password is
              encrypted before saving and verified before connecting.
            </p>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <Label htmlFor="personal_smtp_user">Your Email Address</Label>
                <Input
                  id="personal_smtp_user"
                  type="email"
                  required
                  value={smtpUser}
                  onChange={(e) => setSmtpUser(e.target.value)}
                />
              </div>
              <div>
                <Label htmlFor="personal_smtp_pass">App Password</Label>
                <Input
                  id="personal_smtp_pass"
                  type="password"
                  required
                  placeholder="16-char app password"
                  value={smtpPassword}
                  onChange={(e) => setSmtpPassword(e.target.value)}
                />
              </div>
              <div>
                <Label htmlFor="personal_smtp_host">SMTP Host</Label>
                <Input
                  id="personal_smtp_host"
                  required
                  value={smtpHost}
                  onChange={(e) => setSmtpHost(e.target.value)}
                />
              </div>
              <div>
                <Label htmlFor="personal_smtp_port">SMTP Port</Label>
                <Input
                  id="personal_smtp_port"
                  type="number"
                  required
                  value={smtpPort}
                  onChange={(e) => setSmtpPort(e.target.value)}
                />
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="ghost" size="sm" onClick={() => setShowSmtpForm(false)}>
                Cancel
              </Button>
              <Button type="submit" size="sm" disabled={connectSmtpMutation.isPending}>
                <Check className="h-4 w-4" />
                {connectSmtpMutation.isPending ? "Verifying..." : "Verify & Connect Email"}
              </Button>
            </div>
          </form>
        )}
      </Card>
    </div>
  );
}
