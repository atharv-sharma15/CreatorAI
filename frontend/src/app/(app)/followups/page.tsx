"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Sparkles } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import type { FollowUpChannel, FollowUpStatus } from "@/types/api";
import { FollowUpCard } from "@/components/FollowUpCard";
import { Button, Card } from "@/components/ui/primitives";

const STATUS_FILTERS: Array<{ label: string; value: FollowUpStatus | "" }> = [
  { label: "Pending Review", value: "DRAFT" },
  { label: "Sent", value: "SENT" },
  { label: "Failed", value: "FAILED" },
  { label: "Discarded", value: "DISCARDED" },
  { label: "All", value: "" },
];

export default function FollowUpsPage() {
  const queryClient = useQueryClient();
  const [status, setStatus] = useState<FollowUpStatus | "">("DRAFT");
  const [channel, setChannel] = useState<FollowUpChannel | "">("");
  const [scanMsg, setScanMsg] = useState<{ type: "info" | "error"; text: string } | null>(null);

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

  const scanMutation = useMutation({
    mutationFn: () => api.scanFollowUps(),
    onSuccess: (res) => {
      const s = res.data;
      setScanMsg({
        type: "info",
        text: `AI scan complete: scanned ${s.scanned} deal(s), updated ${s.updated} status(es), created ${s.drafts_created} new draft(s).`,
      });
      queryClient.invalidateQueries({ queryKey: ["followups"] });
      queryClient.invalidateQueries({ queryKey: ["collaborations"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (err) => {
      setScanMsg({
        type: "error",
        text: err instanceof ApiError ? err.message : "Could not run AI scan.",
      });
    },
  });

  const items = query.data?.data || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Follow-up Inbox</h1>
          <p className="text-sm text-slate-600">
            Review, edit, and approve AI-drafted reminders before sending via Email or WhatsApp.
          </p>
        </div>
        <Button onClick={() => scanMutation.mutate()} disabled={scanMutation.isPending}>
          <Sparkles className="h-4 w-4" />
          {scanMutation.isPending ? "Scanning deals..." : "Run AI Scan Now"}
        </Button>
      </div>

      {scanMsg && (
        <div
          className={`rounded-lg border px-4 py-3 text-xs ${
            scanMsg.type === "error"
              ? "border-rose-200 bg-rose-50 text-rose-700"
              : "border-indigo-200 bg-indigo-50 text-indigo-800"
          }`}
        >
          {scanMsg.text}
        </div>
      )}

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
          No follow-ups match the selected filters. Click &ldquo;Run AI Scan Now&rdquo; to scan due and overdue deals.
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
