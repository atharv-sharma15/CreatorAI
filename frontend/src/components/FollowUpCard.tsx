"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, ExternalLink, Mail, MessageCircle, RefreshCw, Send, Trash2 } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { formatDate, generateIdempotencyKey } from "@/lib/utils";
import type { FollowUp } from "@/types/api";
import {
  Button,
  Card,
  FollowUpStatusBadge,
  Input,
  Label,
  Textarea,
  TierBadge,
} from "@/components/ui/primitives";

function buildClientWaMeUrl(phone: string | null | undefined, message: string): string | null {
  if (!phone) return null;
  const digits = phone.replace(/\D/g, "");
  if (!digits) return null;
  const e164Digits = digits.length === 10 ? `91${digits}` : digits;
  return `https://wa.me/${e164Digits}?text=${encodeURIComponent(message)}`;
}

export function FollowUpCard({
  followup,
  showBrandLink = false,
}: {
  followup: FollowUp;
  showBrandLink?: boolean;
}) {
  const queryClient = useQueryClient();
  const [subject, setSubject] = useState(followup.subject || "");
  const [body, setBody] = useState(followup.edited_message || followup.generated_message);
  const [editing, setEditing] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "error" | "success"; text: string } | null>(null);
  const [sendKey] = useState(() => generateIdempotencyKey());

  useEffect(() => {
    setSubject(followup.subject || "");
    setBody(followup.edited_message || followup.generated_message);
  }, [followup.subject, followup.edited_message, followup.generated_message]);

  const isActionable = followup.status === "DRAFT" || followup.status === "FAILED";
  const currentBody = body || followup.edited_message || followup.generated_message;
  const waMeHref =
    followup.channel === "WHATSAPP"
      ? buildClientWaMeUrl(followup.contact_phone, currentBody) || followup.wa_me_url || null
      : null;

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ["followups"] });
    queryClient.invalidateQueries({ queryKey: ["collaboration", followup.collaboration_id] });
  };

  const editMutation = useMutation({
    mutationFn: () =>
      api.editFollowUp(followup.id, {
        subject: followup.channel === "EMAIL" ? subject : undefined,
        edited_message: body,
      }),
    onSuccess: () => {
      setEditing(false);
      setFeedback({ type: "success", text: "Draft saved." });
      refresh();
    },
    onError: (err) => {
      setFeedback({ type: "error", text: err instanceof ApiError ? err.message : "Could not save draft." });
    },
  });

  const regenerateMutation = useMutation({
    mutationFn: () => api.regenerateFollowUp(followup.id),
    onSuccess: (res) => {
      setEditing(false);
      setSubject(res.data.subject || "");
      setBody(res.data.edited_message || res.data.generated_message);
      setFeedback({
        type: "success",
        text: "Draft refreshed. Review and edit before sending.",
      });
      refresh();
    },
    onError: (err) => {
      setFeedback({ type: "error", text: err instanceof ApiError ? err.message : "Could not regenerate draft." });
    },
  });

  const sendMutation = useMutation({
    mutationFn: async () => {
      if (editing) {
        await api.editFollowUp(followup.id, {
          subject: followup.channel === "EMAIL" ? subject : undefined,
          edited_message: body,
        });
      }
      if (followup.channel === "EMAIL") {
        return api.sendEmail(followup.id, sendKey);
      }
      return api.sendWhatsApp(followup.id, sendKey);
    },
    onSuccess: (res) => {
      setEditing(false);
      if (followup.channel === "EMAIL") {
        const senderMode = "sender_mode" in res.data ? res.data.sender_mode : undefined;
        const sentFrom = "sent_from" in res.data ? res.data.sent_from : undefined;
        if (senderMode === "GMAIL_OAUTH" || senderMode === "PERSONAL_SMTP") {
          setFeedback({ type: "success", text: `Email sent from ${sentFrom}.` });
        } else {
          setFeedback({
            type: "success",
            text: "Email sent. Any reply from the brand will go straight to your email.",
          });
        }
      } else {
        const mode = "delivery_mode" in res.data && res.data.delivery_mode ? res.data.delivery_mode : "API";
        setFeedback({
          type: "success",
          text:
            mode === "MOCK"
              ? 'Marked as sent. Click "Open in WhatsApp" to send directly from WhatsApp.'
              : "WhatsApp message sent.",
        });
      }
      refresh();
    },
    onError: (err) => {
      setFeedback({ type: "error", text: err instanceof ApiError ? err.message : "Failed to send message." });
      refresh();
    },
  });

  const discardMutation = useMutation({
    mutationFn: () => api.discardFollowUp(followup.id),
    onSuccess: () => {
      setFeedback({ type: "success", text: "Draft discarded." });
      refresh();
    },
    onError: (err) => {
      setFeedback({ type: "error", text: err instanceof ApiError ? err.message : "Could not discard draft." });
    },
  });

  const busy =
    sendMutation.isPending ||
    discardMutation.isPending ||
    regenerateMutation.isPending ||
    editMutation.isPending;

  return (
    <Card className="p-5">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
            {followup.channel === "EMAIL" ? (
              <Mail className="h-3.5 w-3.5 text-indigo-600" />
            ) : (
              <MessageCircle className="h-3.5 w-3.5 text-emerald-600" />
            )}
            {followup.channel}
          </span>
          <TierBadge tier={followup.tier} />
          <FollowUpStatusBadge status={followup.status} />
          {showBrandLink && followup.brand_name && (
            <Link
              href={`/collaborations/${followup.collaboration_id}`}
              className="text-sm font-semibold text-indigo-600 hover:underline"
            >
              {followup.brand_name}
            </Link>
          )}
        </div>
        <span className="text-xs text-slate-500">
          {followup.sent_at ? `Sent ${formatDate(followup.sent_at)}` : `Drafted ${formatDate(followup.created_at)}`}
        </span>
      </div>

      {feedback && (
        <div
          className={`mb-3 rounded-lg px-3 py-2 text-xs ${
            feedback.type === "error"
              ? "border border-rose-200 bg-rose-50 text-rose-700"
              : "border border-emerald-200 bg-emerald-50 text-emerald-700"
          }`}
        >
          {feedback.text}
        </div>
      )}

      {editing ? (
        <div className="space-y-3">
          {followup.channel === "EMAIL" && (
            <div>
              <Label>Email Subject</Label>
              <Input value={subject} onChange={(e) => setSubject(e.target.value)} />
            </div>
          )}
          <div>
            <Label>Message Body</Label>
            <Textarea rows={6} value={body} onChange={(e) => setBody(e.target.value)} />
          </div>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" onClick={() => editMutation.mutate()} disabled={busy}>
              <Check className="h-3.5 w-3.5" />
              {editMutation.isPending ? "Saving..." : "Save Edits"}
            </Button>
            <Button
              size="sm"
              variant="outline"
              onClick={() => {
                setSubject(followup.subject || "");
                setBody(followup.edited_message || followup.generated_message);
                setEditing(false);
              }}
            >
              Cancel
            </Button>
          </div>
        </div>
      ) : (
        <div className="space-y-2">
          {followup.channel === "EMAIL" && followup.subject && (
            <div className="text-sm font-semibold text-slate-900">Subject: {followup.subject}</div>
          )}
          <div className="whitespace-pre-wrap rounded-lg border border-slate-100 bg-slate-50 p-3.5 text-sm leading-relaxed text-slate-700">
            {followup.edited_message || followup.generated_message}
          </div>
        </div>
      )}

      {(isActionable || waMeHref) && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
          <div className="flex flex-wrap gap-2">
            {isActionable && (
              <Button size="sm" onClick={() => sendMutation.mutate()} disabled={busy}>
                <Send className="h-3.5 w-3.5" />
                {sendMutation.isPending
                  ? "Sending..."
                  : followup.status === "FAILED"
                  ? `Retry ${followup.channel === "EMAIL" ? "Email" : "WhatsApp"}`
                  : `Approve & Send ${followup.channel === "EMAIL" ? "Email" : "WhatsApp"}`}
              </Button>
            )}
            {waMeHref && (
              <a
                href={waMeHref}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-medium text-emerald-700 transition-colors hover:bg-emerald-100"
              >
                <ExternalLink className="h-3.5 w-3.5" />
                Open in WhatsApp
              </a>
            )}
            {isActionable && !editing && (
              <>
                <Button size="sm" variant="outline" onClick={() => setEditing(true)} disabled={busy}>
                  Edit Draft
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => regenerateMutation.mutate()}
                  disabled={busy}
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${regenerateMutation.isPending ? "animate-spin" : ""}`} />
                  {regenerateMutation.isPending ? "Regenerating..." : "Regenerate"}
                </Button>
              </>
            )}
          </div>
          {isActionable && (
            <Button
              size="sm"
              variant="ghost"
              className="text-rose-600 hover:bg-rose-50 hover:text-rose-700"
              onClick={() => discardMutation.mutate()}
              disabled={busy}
            >
              <Trash2 className="h-3.5 w-3.5" />
              Discard
            </Button>
          )}
        </div>
      )}
    </Card>
  );
}
