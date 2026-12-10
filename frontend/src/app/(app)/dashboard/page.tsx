"use client";

import Link from "next/link";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Plus } from "lucide-react";
import { api } from "@/lib/api";
import { formatDate, formatINR } from "@/lib/utils";
import { useAuth } from "@/components/providers";
import { CollaborationModal } from "@/components/CollaborationModal";
import { Button, Card, StatusBadge, TierBadge } from "@/components/ui/primitives";

function greeting(): string {
  const h = new Date().getHours();
  if (h < 5) return "Burning the midnight oil";
  if (h < 12) return "Good morning";
  if (h < 17) return "Good afternoon";
  return "Good evening";
}

export default function DashboardPage() {
  const { user } = useAuth();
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
  const overdueCount = overdueQuery.data?.meta?.total_items ?? overdueDeals.length;
  const pendingDrafts = draftsQuery.data?.data || [];
  const draftCount = draftsQuery.data?.meta?.total_items ?? pendingDrafts.length;

  const owed = totals ? totals.pending_amount + totals.overdue_amount : 0;
  const total = totals?.total_revenue || 0;
  const pct = (v: number) => (total > 0 ? Math.max(0, Math.min(100, (v / total) * 100)) : 0);
  const firstName = (user?.name || "there").split(" ")[0];

  const subline = !totals
    ? "Crunching the numbers…"
    : total === 0
    ? "No deals yet. Add your first one and we'll start keeping score."
    : overdueCount > 0
    ? `${overdueCount} ${overdueCount === 1 ? "deal is" : "deals are"} running late${
        draftCount > 0 ? ` and ${draftCount} ${draftCount === 1 ? "nudge is" : "nudges are"} waiting on you.` : "."
      }`
    : owed > 0
    ? "Nobody's late yet. Nice."
    : "Everything's paid. Go celebrate.";

  const tiles = [
    { label: "Collected", value: totals?.paid_amount, bg: "bg-mint", note: "already in your account" },
    { label: "Coming up", value: totals?.pending_amount, bg: "bg-butter", note: "not due yet, or due this week" },
    { label: "Late", value: totals?.overdue_amount, bg: "bg-tangerine text-white", note: "past the due date" },
    { label: "All deals", value: totals?.total_revenue, bg: "bg-lilac", note: "total value, minus cancelled" },
  ];

  return (
    <div className="space-y-7">
      {/* Hero */}
      <section className="relative overflow-hidden rounded-3xl border-2 border-ink bg-ink p-7 text-paper shadow-pop-lg md:p-9">
        <div className="pointer-events-none absolute -right-10 -top-10 h-44 w-44 rounded-full border-[18px] border-tangerine/90" />
        <div className="pointer-events-none absolute -right-2 top-16 h-20 w-20 rounded-full bg-butter" />

        <div className="relative">
          <p className="font-display text-sm font-bold text-paper/60">
            {greeting()}, {firstName}.
          </p>
          <p className="mt-3 font-display text-lg font-bold text-paper/80">Brands currently owe you</p>
          <div className="num mt-1 text-5xl font-medium text-tangerine md:text-7xl">
            {totals ? formatINR(owed) : "₹ —"}
          </div>
          <p className="mt-3 max-w-md text-sm text-paper/70">{subline}</p>

          {total > 0 && (
            <div className="mt-6 max-w-xl">
              <div className="flex h-4 overflow-hidden rounded-full border-2 border-paper/80 bg-paper/10">
                <div className="bg-mint" style={{ width: `${pct(totals?.paid_amount || 0)}%` }} />
                <div className="bg-butter" style={{ width: `${pct(totals?.pending_amount || 0)}%` }} />
                <div className="bg-tangerine" style={{ width: `${pct(totals?.overdue_amount || 0)}%` }} />
              </div>
              <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-[11px] font-bold text-paper/60">
                <span className="flex items-center gap-1.5"><i className="h-2.5 w-2.5 rounded-sm bg-mint" /> collected</span>
                <span className="flex items-center gap-1.5"><i className="h-2.5 w-2.5 rounded-sm bg-butter" /> coming up</span>
                <span className="flex items-center gap-1.5"><i className="h-2.5 w-2.5 rounded-sm bg-tangerine" /> late</span>
              </div>
            </div>
          )}

          <div className="mt-7 flex flex-wrap gap-3">
            <button
              type="button"
              onClick={() => setCreateOpen(true)}
              className="inline-flex items-center gap-2 rounded-xl border-2 border-paper bg-tangerine px-4 py-2.5 text-sm font-extrabold text-ink shadow-[3px_3px_0_0_#f4eee1] transition-all hover:-translate-y-0.5 hover:shadow-[4px_5px_0_0_#f4eee1] active:translate-y-0 active:shadow-none"
            >
              <Plus className="h-4 w-4" strokeWidth={3} /> Log a deal
            </button>
            <Link
              href="/followups"
              className="inline-flex items-center gap-2 rounded-xl border-2 border-paper/40 px-4 py-2.5 text-sm font-bold text-paper transition-colors hover:border-paper hover:bg-white/10"
            >
              Review nudges {draftCount > 0 && <span className="rounded-full bg-butter px-2 text-xs font-extrabold text-ink">{draftCount}</span>}
            </Link>
          </div>
        </div>
      </section>

      {/* Tiles */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {tiles.map((t, i) => (
          <div
            key={t.label}
            className={`rounded-2xl border-2 border-ink p-4 shadow-pop transition-transform hover:-translate-y-1 ${t.bg} ${
              i % 2 === 0 ? "-rotate-[0.6deg]" : "rotate-[0.6deg]"
            }`}
          >
            <div className="text-[11px] font-extrabold uppercase tracking-wider opacity-70">{t.label}</div>
            <div className="num mt-2 text-2xl font-medium md:text-3xl">
              {t.value === undefined ? "—" : formatINR(t.value)}
            </div>
            <div className="mt-1 text-[11px] font-medium opacity-70">{t.note}</div>
          </div>
        ))}
      </div>

      {/* Panels */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card className="p-5">
          <div className="mb-4 flex items-start justify-between gap-3">
            <div>
              <h2 className="text-xl font-extrabold">Running late</h2>
              <p className="text-xs text-slate-500">Past due and still unpaid</p>
            </div>
            <Link
              href="/collaborations?status=OVERDUE"
              className="inline-flex items-center gap-1 text-xs font-extrabold text-tangerine hover:underline"
            >
              See all <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          {overdueDeals.length === 0 ? (
            <div className="rounded-xl border-2 border-dashed border-ink/20 py-9 text-center text-sm font-medium text-slate-500">
              Nobody&apos;s late. Enjoy it while it lasts.
            </div>
          ) : (
            <div className="space-y-2.5">
              {overdueDeals.map((deal) => (
                <Link
                  key={deal.id}
                  href={`/collaborations/${deal.id}`}
                  className="flex items-center justify-between gap-3 rounded-xl border-2 border-ink/10 bg-slate-50 px-3.5 py-3 transition-all hover:border-ink hover:bg-white hover:shadow-pop-sm"
                >
                  <div className="min-w-0">
                    <div className="truncate font-display text-base font-extrabold">{deal.brand_name}</div>
                    <div className="text-xs text-slate-500">
                      due {formatDate(deal.due_date)} · <b className="text-tangerine">{deal.overdue_days}d late</b>
                    </div>
                  </div>
                  <div className="shrink-0 text-right">
                    <div className="num text-base font-medium">{formatINR(deal.balance)}</div>
                    <StatusBadge status={deal.status} />
                  </div>
                </Link>
              ))}
            </div>
          )}
        </Card>

        <Card className="p-5">
          <div className="mb-4 flex items-start justify-between gap-3">
            <div>
              <h2 className="text-xl font-extrabold">Nudges waiting on you</h2>
              <p className="text-xs text-slate-500">Nothing sends until you approve it</p>
            </div>
            <Link
              href="/followups"
              className="inline-flex items-center gap-1 text-xs font-extrabold text-tangerine hover:underline"
            >
              Open inbox <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          {pendingDrafts.length === 0 ? (
            <div className="rounded-xl border-2 border-dashed border-ink/20 py-9 text-center text-sm font-medium text-slate-500">
              Inbox zero. Open a deal and hit &ldquo;Draft email&rdquo; when you need one.
            </div>
          ) : (
            <div className="space-y-2.5">
              {pendingDrafts.map((draft) => (
                <Link
                  key={draft.id}
                  href="/followups"
                  className="block rounded-xl border-2 border-ink/10 bg-slate-50 px-3.5 py-3 transition-all hover:border-ink hover:bg-white hover:shadow-pop-sm"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate font-display text-base font-extrabold">
                      {draft.brand_name || "Deal"}{" "}
                      <span className="font-sans text-xs font-bold text-slate-500">
                        via {draft.channel === "EMAIL" ? "email" : "WhatsApp"}
                      </span>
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
