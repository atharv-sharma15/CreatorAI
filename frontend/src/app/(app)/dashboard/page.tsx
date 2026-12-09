"use client";

import Link from "next/link";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, ArrowRight, CheckCircle2, Clock, IndianRupee, Plus } from "lucide-react";
import { api } from "@/lib/api";
import { formatDate, formatINR } from "@/lib/utils";
import { CollaborationModal } from "@/components/CollaborationModal";
import { Button, Card, StatusBadge, TierBadge } from "@/components/ui/primitives";

export default function DashboardPage() {
  const [createOpen, setCreateOpen] = useState(false);

  const dashboardQuery = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => api.getDashboard(),
  });

  const overdueQuery = useQuery({
    queryKey: ["collaborations", "overdue-preview"],
    queryFn: () => api.listCollaborations({ status: "OVERDUE", page: 1, page_size: 5, sort: "due_date" }),
  });

  const draftsQuery = useQuery({
    queryKey: ["followups", "drafts-preview"],
    queryFn: () => api.listFollowUps({ status: "DRAFT", page: 1, page_size: 5 }),
  });

  const totals = dashboardQuery.data?.data;
  const overdueDeals = overdueQuery.data?.data || [];
  const pendingDrafts = draftsQuery.data?.data || [];

  const metrics = [
    {
      label: "Total Revenue",
      value: totals ? formatINR(totals.total_revenue) : "—",
      sub: "All active & completed deals",
      icon: IndianRupee,
      accent: "text-indigo-600 bg-indigo-50",
    },
    {
      label: "Paid Amount",
      value: totals ? formatINR(totals.paid_amount) : "—",
      sub: "Collected payments",
      icon: CheckCircle2,
      accent: "text-emerald-600 bg-emerald-50",
    },
    {
      label: "Pending Amount",
      value: totals ? formatINR(totals.pending_amount) : "—",
      sub: "Active & due within 7 days",
      icon: Clock,
      accent: "text-amber-600 bg-amber-50",
    },
    {
      label: "Overdue Amount",
      value: totals ? formatINR(totals.overdue_amount) : "—",
      sub: "Past due date & unpaid",
      icon: AlertTriangle,
      accent: "text-rose-600 bg-rose-50",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Dashboard</h1>
          <p className="text-sm text-slate-600">
            Real-time overview of your brand deals, balances, and AI follow-ups awaiting approval.
          </p>
        </div>
        <Button onClick={() => setCreateOpen(true)}>
          <Plus className="h-4 w-4" />
          New Collaboration
        </Button>
      </div>

      {/* 4 Summary Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {metrics.map((m) => {
          const Icon = m.icon;
          return (
            <Card key={m.label} className="p-5">
              <div className="flex items-start justify-between">
                <div>
                  <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{m.label}</p>
                  <p className="mt-2 text-2xl font-bold text-slate-900">{m.value}</p>
                  <p className="mt-1 text-xs text-slate-500">{m.sub}</p>
                </div>
                <div className={`rounded-lg p-2.5 ${m.accent}`}>
                  <Icon className="h-5 w-5" />
                </div>
              </div>
            </Card>
          );
        })}
      </div>

      {/* Two-column Action Panels */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Overdue Collaborations */}
        <Card className="p-5">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Overdue Collaborations</h2>
              <p className="text-xs text-slate-500">Deals past due date with unpaid balance</p>
            </div>
            <Link
              href="/collaborations?status=OVERDUE"
              className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:text-indigo-700"
            >
              View all <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          {overdueDeals.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-200 py-8 text-center text-sm text-slate-500">
              No overdue collaborations right now.
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {overdueDeals.map((deal) => (
                <Link
                  key={deal.id}
                  href={`/collaborations/${deal.id}`}
                  className="flex items-center justify-between py-3 hover:bg-slate-50"
                >
                  <div>
                    <div className="font-medium text-slate-900">{deal.brand_name}</div>
                    <div className="text-xs text-slate-500">
                      Due {formatDate(deal.due_date)} · {deal.overdue_days}d overdue
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="font-semibold text-rose-600">{formatINR(deal.balance)}</div>
                    <StatusBadge status={deal.status} />
                  </div>
                </Link>
              ))}
            </div>
          )}
        </Card>

        {/* Pending Follow-up Drafts */}
        <Card className="p-5">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-slate-900">AI Drafts Ready for Review</h2>
              <p className="text-xs text-slate-500">Nothing is sent until you review and approve</p>
            </div>
            <Link
              href="/followups"
              className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:text-indigo-700"
            >
              Open inbox <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          {pendingDrafts.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-200 py-8 text-center text-sm text-slate-500">
              No pending drafts. Generate one from any collaboration page or wait for the 10:00 IST scan.
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {pendingDrafts.map((draft) => (
                <Link
                  key={draft.id}
                  href="/followups"
                  className="block py-3 hover:bg-slate-50"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-slate-900">
                      {draft.brand_name || "Collaboration"} ({draft.channel})
                    </span>
                    <TierBadge tier={draft.tier} />
                  </div>
                  <p className="mt-1 line-clamp-2 text-xs text-slate-600">
                    {draft.edited_message || draft.generated_message}
                  </p>
                </Link>
              ))}
            </div>
          )}
        </Card>
      </div>

      <CollaborationModal open={createOpen} onClose={() => setCreateOpen(false)} />
    </div>
  );
}
