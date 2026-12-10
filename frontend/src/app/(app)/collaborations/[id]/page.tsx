"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Mail, MessageCircle, Pencil, RotateCcw, Sparkles, Trash2 } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { paymentSchema, type PaymentFormValues } from "@/lib/schemas";
import { formatDate, formatINR } from "@/lib/utils";
import type { FollowUpChannel } from "@/types/api";
import { CollaborationModal } from "@/components/CollaborationModal";
import { FollowUpCard } from "@/components/FollowUpCard";
import { Button, Card, Input, Label, StatusBadge } from "@/components/ui/primitives";

export default function CollaborationDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const queryClient = useQueryClient();
  const id = params.id;

  const [editOpen, setEditOpen] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [draftFeedback, setDraftFeedback] = useState<{ type: "error" | "info"; text: string } | null>(null);

  const detailQuery = useQuery({
    queryKey: ["collaboration", id],
    queryFn: () => api.getCollaboration(id),
    enabled: Boolean(id),
  });

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<PaymentFormValues>({
    resolver: zodResolver(paymentSchema),
  });

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: ["collaboration", id] });
    queryClient.invalidateQueries({ queryKey: ["collaborations"] });
    queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    queryClient.invalidateQueries({ queryKey: ["followups"] });
  };

  const paymentMutation = useMutation({
    mutationFn: (values: PaymentFormValues) =>
      api.recordPayment(id, {
        amount: values.amount,
        paid_date: values.paid_date || undefined,
        reference: values.reference || null,
      }),
    onSuccess: () => {
      setActionError(null);
      reset();
      invalidateAll();
    },
    onError: (err) => setActionError(err instanceof ApiError ? err.message : "Failed to record payment."),
  });

  const reverseMutation = useMutation({
    mutationFn: (paymentId: string) => api.reversePayment(paymentId),
    onSuccess: () => {
      setActionError(null);
      invalidateAll();
    },
    onError: (err) => setActionError(err instanceof ApiError ? err.message : "Failed to reverse payment."),
  });

  const generateMutation = useMutation({
    mutationFn: (channel: FollowUpChannel) => api.generateFollowUp({ collaboration_id: id, channel }),
    onSuccess: () => {
      setActionError(null);
      setDraftFeedback({
        type: "info",
        text: "Draft ready below. Review, tweak if you want, and hit Approve & Send.",
      });
      invalidateAll();
    },
    onError: (err) => {
      const msg =
        err instanceof ApiError && err.errorCode === "DUPLICATE_FOLLOWUP"
          ? `${err.message} Scroll down to review, edit, regenerate, or discard the existing draft.`
          : err instanceof ApiError
          ? err.message
          : "Failed to generate draft.";
      setDraftFeedback({ type: "error", text: msg });
    },
  });

  const toggleCancelMutation = useMutation({
    mutationFn: (nextStatus: "ACTIVE" | "CANCELLED") => api.updateCollaboration(id, { status: nextStatus }),
    onSuccess: () => {
      setActionError(null);
      invalidateAll();
    },
    onError: (err) => setActionError(err instanceof ApiError ? err.message : "Could not update status."),
  });

  const deleteMutation = useMutation({
    mutationFn: () => api.deleteCollaboration(id),
    onSuccess: () => {
      invalidateAll();
      router.replace("/collaborations");
    },
    onError: (err) => setActionError(err instanceof ApiError ? err.message : "Could not delete collaboration."),
  });

  if (detailQuery.isLoading) {
    return <div className="p-8 text-sm text-slate-500">Loading collaboration details...</div>;
  }

  const deal = detailQuery.data?.data;
  if (!deal) {
    return (
      <Card className="p-8 text-center">
        <p className="text-sm font-medium text-slate-900">Collaboration not found.</p>
        <Link href="/collaborations" className="mt-3 inline-block text-sm text-indigo-600 hover:underline">
          Back to Collaborations
        </Link>
      </Card>
    );
  }

  const paidPercent = deal.amount > 0 ? Math.min(100, Math.round((deal.paid_amount / deal.amount) * 100)) : 0;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Link
            href="/collaborations"
            className="mb-2 inline-flex items-center gap-1 text-xs font-medium text-slate-500 hover:text-slate-900"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Collaborations
          </Link>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">{deal.brand_name}</h1>
            <StatusBadge status={deal.status} />
          </div>
          <p className="mt-1 text-sm text-slate-600">
            {deal.agency_name ? `${deal.agency_name} · ` : ""}
            Contact: {deal.contact_person}
            {deal.contact_email ? ` (${deal.contact_email})` : ""}
            {deal.contact_phone ? ` · ${deal.contact_phone}` : ""}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {deal.status !== "PAID" && (
            <Button variant="outline" size="sm" onClick={() => setEditOpen(true)}>
              <Pencil className="h-3.5 w-3.5" /> Edit
            </Button>
          )}
          {deal.status !== "PAID" && deal.status !== "CANCELLED" && (
            <Button
              variant="outline"
              size="sm"
              onClick={() => toggleCancelMutation.mutate("CANCELLED")}
              disabled={toggleCancelMutation.isPending}
            >
              Cancel Deal
            </Button>
          )}
          {deal.status === "CANCELLED" && (
            <Button
              variant="outline"
              size="sm"
              onClick={() => toggleCancelMutation.mutate("ACTIVE")}
              disabled={toggleCancelMutation.isPending}
            >
              Reopen Deal
            </Button>
          )}
          <Button
            variant="ghost"
            size="sm"
            className="text-rose-600 hover:bg-rose-50 hover:text-rose-700"
            onClick={() => {
              if (window.confirm("Delete this collaboration?")) {
                deleteMutation.mutate();
              }
            }}
          >
            <Trash2 className="h-3.5 w-3.5" /> Delete
          </Button>
        </div>
      </div>

      {actionError && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {actionError}
        </div>
      )}

      {/* Payment Summary Card */}
      <Card className="p-5">
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          <div>
            <p className="text-xs text-slate-500">Deal Amount</p>
            <p className="mt-1 text-lg font-bold text-slate-900">{formatINR(deal.amount)}</p>
          </div>
          <div>
            <p className="text-xs text-slate-500">Paid</p>
            <p className="mt-1 text-lg font-bold text-emerald-600">{formatINR(deal.paid_amount)}</p>
          </div>
          <div>
            <p className="text-xs text-slate-500">Balance</p>
            <p className="mt-1 text-lg font-bold text-rose-600">{formatINR(deal.balance)}</p>
          </div>
          <div>
            <p className="text-xs text-slate-500">Due Date</p>
            <p className="mt-1 text-lg font-bold text-slate-900">{formatDate(deal.due_date)}</p>
            {deal.overdue_days > 0 && (
              <p className="text-xs font-medium text-rose-600">{deal.overdue_days} days overdue</p>
            )}
          </div>
        </div>

        <div className="mt-4">
          <div className="mb-1 flex justify-between text-xs text-slate-500">
            <span>Collection Progress</span>
            <span>{paidPercent}%</span>
          </div>
          <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
            <div className="h-full rounded-full bg-emerald-500 transition-all" style={{ width: `${paidPercent}%` }} />
          </div>
        </div>

        {deal.notes && (
          <div className="mt-4 border-t border-slate-100 pt-3 text-sm text-slate-600">
            <span className="font-medium text-slate-800">Notes: </span>
            {deal.notes}
          </div>
        )}
      </Card>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
        {/* Payments Column */}
        <div className="space-y-4 lg:col-span-2">
          <Card className="p-5">
            <h2 className="mb-3 text-base font-semibold text-slate-900">Record Payment</h2>
            {deal.status === "PAID" ? (
              <p className="text-sm text-emerald-700">This collaboration is fully paid.</p>
            ) : deal.status === "CANCELLED" ? (
              <p className="text-sm text-slate-500">Reopen this deal to record a payment.</p>
            ) : (
              <form onSubmit={handleSubmit((vals) => paymentMutation.mutate(vals))} className="space-y-3">
                <div>
                  <Label htmlFor="pay_amount">Amount (Max {formatINR(deal.balance)})</Label>
                  <Input
                    id="pay_amount"
                    type="number"
                    step="0.01"
                    placeholder={String(deal.balance)}
                    {...register("amount")}
                  />
                  {errors.amount && <p className="mt-1 text-xs text-rose-600">{errors.amount.message}</p>}
                </div>
                <div>
                  <Label htmlFor="paid_date">Payment Date</Label>
                  <Input id="paid_date" type="date" {...register("paid_date")} />
                </div>
                <div>
                  <Label htmlFor="reference">UTR / Invoice Reference</Label>
                  <Input id="reference" placeholder="UTR889912345" {...register("reference")} />
                </div>
                <Button type="submit" className="w-full" disabled={paymentMutation.isPending}>
                  {paymentMutation.isPending ? "Recording..." : "Record Payment"}
                </Button>
              </form>
            )}
          </Card>

          <Card className="p-5">
            <h2 className="mb-3 text-base font-semibold text-slate-900">Payment History</h2>
            {deal.payments.length === 0 ? (
              <p className="text-xs text-slate-500">No payments recorded yet.</p>
            ) : (
              <div className="divide-y divide-slate-100">
                {deal.payments.map((p) => (
                  <div key={p.id} className="flex items-center justify-between py-2.5 text-sm">
                    <div>
                      <div className={p.status === "REVERSED" ? "line-through text-slate-400" : "font-semibold text-slate-900"}>
                        {formatINR(p.amount)}
                      </div>
                      <div className="text-xs text-slate-500">
                        {formatDate(p.paid_date)} {p.reference ? `· ${p.reference}` : ""}
                      </div>
                    </div>
                    {p.status === "PAID" ? (
                      <Button
                        size="sm"
                        variant="ghost"
                        className="text-xs text-slate-500 hover:text-rose-600"
                        onClick={() => reverseMutation.mutate(p.id)}
                        disabled={reverseMutation.isPending}
                      >
                        <RotateCcw className="h-3.5 w-3.5" /> Reverse
                      </Button>
                    ) : (
                      <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-500">
                        REVERSED
                      </span>
                    )}
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>

        {/* AI Follow-Ups Column */}
        <div className="space-y-4 lg:col-span-3">
          <Card className="p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="flex items-center gap-1.5 text-base font-semibold text-slate-900">
                  <Sparkles className="h-4 w-4 text-indigo-600" /> AI Follow-Up Drafts
                </h2>
                <p className="text-xs text-slate-500">
                  Rules pick the tone tier automatically. You review and edit before sending.
                </p>
              </div>
              {deal.status !== "PAID" && deal.status !== "CANCELLED" && (
                <div className="flex flex-wrap gap-2">
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={generateMutation.isPending || !deal.contact_email}
                    onClick={() => generateMutation.mutate("EMAIL")}
                  >
                    <Mail className="h-3.5 w-3.5" /> Draft Email
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={generateMutation.isPending || !deal.contact_phone}
                    onClick={() => generateMutation.mutate("WHATSAPP")}
                  >
                    <MessageCircle className="h-3.5 w-3.5" /> Draft WhatsApp
                  </Button>
                </div>
              )}
            </div>
            {draftFeedback && (
              <div
                className={`mt-3 rounded-lg border px-3 py-2 text-xs ${
                  draftFeedback.type === "error"
                    ? "border-amber-200 bg-amber-50 text-amber-900"
                    : "border-indigo-200 bg-indigo-50 text-indigo-800"
                }`}
              >
                {draftFeedback.text}
              </div>
            )}
          </Card>

          {deal.followups.length === 0 ? (
            <Card className="p-8 text-center text-sm text-slate-500">
              No follow-up drafts yet for this deal. Click &ldquo;Draft Email&rdquo; or &ldquo;Draft WhatsApp&rdquo; above.
            </Card>
          ) : (
            <div className="space-y-4">
              {deal.followups.map((f) => (
                <FollowUpCard key={f.id} followup={f} />
              ))}
            </div>
          )}
        </div>
      </div>

      <CollaborationModal open={editOpen} onClose={() => setEditOpen(false)} existing={deal} />
    </div>
  );
}
