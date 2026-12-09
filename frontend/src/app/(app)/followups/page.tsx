"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { FollowUpChannel, FollowUpStatus } from "@/types/api";
import { FollowUpCard } from "@/components/FollowUpCard";
import { Card } from "@/components/ui/primitives";

const STATUS_FILTERS: Array<{ label: string; value: FollowUpStatus | "" }> = [
  { label: "Pending Review", value: "DRAFT" },
  { label: "Sent", value: "SENT" },
  { label: "Failed", value: "FAILED" },
  { label: "Discarded", value: "DISCARDED" },
  { label: "All", value: "" },
];

export default function FollowUpsPage() {
  const [status, setStatus] = useState<FollowUpStatus | "">("DRAFT");
  const [channel, setChannel] = useState<FollowUpChannel | "">("");

  const query = useQuery({
    queryKey: ["followups", { status, channel }],
    queryFn: () =>
      api.listFollowUps({
        status: status || undefined,
        channel: channel || undefined,
        page: 1,
        page_size: 50,
      }),
  });

  const items = query.data?.data || [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Follow-up Inbox</h1>
        <p className="text-sm text-slate-600">
          Review, edit, and approve AI-drafted reminders before sending via Email or WhatsApp.
        </p>
      </div>

      <Card className="p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-1.5">
            {STATUS_FILTERS.map((tab) => (
              <button
                key={tab.label}
                type="button"
                onClick={() => setStatus(tab.value)}
                className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                  status === tab.value
                    ? "bg-indigo-600 text-white"
                    : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <select
            value={channel}
            onChange={(e) => setChannel(e.target.value as FollowUpChannel | "")}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none"
            aria-label="Filter by channel"
          >
            <option value="">All channels</option>
            <option value="EMAIL">Email</option>
            <option value="WHATSAPP">WhatsApp</option>
          </select>
        </div>
      </Card>

      {query.isLoading ? (
        <div className="p-8 text-center text-sm text-slate-500">Loading follow-ups...</div>
      ) : items.length === 0 ? (
        <Card className="p-12 text-center text-sm text-slate-500">
          No follow-ups match the selected filters.
        </Card>
      ) : (
        <div className="space-y-4">
          {items.map((item) => (
            <FollowUpCard key={item.id} followup={item} showBrandLink />
          ))}
        </div>
      )}
    </div>
  );
}
