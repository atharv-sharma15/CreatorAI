"use client";

import Link from "next/link";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Plus, Search } from "lucide-react";
import { api } from "@/lib/api";
import { formatDate, formatINR } from "@/lib/utils";
import type { CollaborationStatus } from "@/types/api";
import { CollaborationModal } from "@/components/CollaborationModal";
import { Button, Card, Input, StatusBadge } from "@/components/ui/primitives";

const STATUS_TABS: Array<{ label: string; value: CollaborationStatus | "" }> = [
  { label: "All", value: "" },
  { label: "Overdue", value: "OVERDUE" },
  { label: "Due Soon", value: "PAYMENT_PENDING" },
  { label: "Active", value: "ACTIVE" },
  { label: "Paid", value: "PAID" },
  { label: "Cancelled", value: "CANCELLED" },
];

export default function CollaborationsPage() {
  const [status, setStatus] = useState<CollaborationStatus | "">("");
  const [search, setSearch] = useState("");
  const [sort, setSort] = useState("due_date");
  const [page, setPage] = useState(1);
  const [createOpen, setCreateOpen] = useState(false);

  const query = useQuery({
    queryKey: ["collaborations", { status, search, sort, page }],
    queryFn: () =>
      api.listCollaborations({
        status: status || undefined,
        search: search.trim() || undefined,
        sort,
        page,
        page_size: 20,
      }),
  });

  const items = query.data?.data || [];
  const meta = query.data?.meta;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Collaborations</h1>
          <p className="text-sm text-slate-600">
            Manage all brand deals, due dates, partial payments, and follow-up status.
          </p>
        </div>
        <Button onClick={() => setCreateOpen(true)}>
          <Plus className="h-4 w-4" />
          New Collaboration
        </Button>
      </div>

      {/* Filters & Search */}
      <Card className="p-4">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div className="flex flex-wrap gap-1.5">
            {STATUS_TABS.map((tab) => (
              <button
                key={tab.label}
                type="button"
                onClick={() => {
                  setStatus(tab.value);
                  setPage(1);
                }}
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

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative flex-1 sm:w-56">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <Input
                placeholder="Search brand, agency, contact..."
                className="pl-9"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
              />
            </div>

            <select
              value={sort}
              onChange={(e) => setSort(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700 focus:border-indigo-500 focus:outline-none"
              aria-label="Sort collaborations"
            >
              <option value="due_date">Due date (soonest)</option>
              <option value="-due_date">Due date (latest)</option>
              <option value="-amount">Amount (highest)</option>
              <option value="amount">Amount (lowest)</option>
              <option value="-created_at">Newest created</option>
            </select>
          </div>
        </div>
      </Card>

      {/* Table */}
      <Card className="overflow-hidden">
        {query.isLoading ? (
          <div className="p-10 text-center text-sm text-slate-500">Loading collaborations...</div>
        ) : items.length === 0 ? (
          <div className="p-12 text-center">
            <p className="text-sm font-medium text-slate-900">No collaborations found</p>
            <p className="mt-1 text-xs text-slate-500">
              Add your first brand deal to track payment status and generate AI follow-ups.
            </p>
            <Button className="mt-4" size="sm" onClick={() => setCreateOpen(true)}>
              <Plus className="h-4 w-4" />
              Add Collaboration
            </Button>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-4 py-3">Brand / Agency</th>
                  <th className="px-4 py-3">Contact</th>
                  <th className="px-4 py-3 text-right">Amount</th>
                  <th className="px-4 py-3 text-right">Balance</th>
                  <th className="px-4 py-3">Due Date</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3.5">
                      <Link
                        href={`/collaborations/${item.id}`}
                        className="font-semibold text-slate-900 hover:text-indigo-600"
                      >
                        {item.brand_name}
                      </Link>
                      {item.agency_name && (
                        <div className="text-xs text-slate-500">via {item.agency_name}</div>
                      )}
                    </td>
                    <td className="px-4 py-3.5 text-slate-600">
                      <div>{item.contact_person}</div>
                      <div className="text-xs text-slate-400">
                        {item.contact_email || item.contact_phone || "No contact info"}
                      </div>
                    </td>
                    <td className="px-4 py-3.5 text-right font-medium text-slate-900">
                      {formatINR(item.amount)}
                    </td>
                    <td className="px-4 py-3.5 text-right font-semibold text-slate-900">
                      {formatINR(item.balance)}
                    </td>
                    <td className="px-4 py-3.5 text-slate-600">
                      <div>{formatDate(item.due_date)}</div>
                      {item.overdue_days > 0 && (
                        <div className="text-xs font-medium text-rose-600">{item.overdue_days}d overdue</div>
                      )}
                    </td>
                    <td className="px-4 py-3.5">
                      <StatusBadge status={item.status} />
                    </td>
                    <td className="px-4 py-3.5 text-right">
                      <Link
                        href={`/collaborations/${item.id}`}
                        className="text-xs font-semibold text-indigo-600 hover:text-indigo-700"
                      >
                        Manage →
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {meta && meta.total_pages > 1 && (
          <div className="flex items-center justify-between border-t border-slate-100 px-4 py-3 text-xs text-slate-600">
            <span>
              Page {meta.page} of {meta.total_pages} ({meta.total_items} deals)
            </span>
            <div className="flex gap-2">
              <Button size="sm" variant="outline" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
                Previous
              </Button>
              <Button
                size="sm"
                variant="outline"
                disabled={page >= meta.total_pages}
                onClick={() => setPage((p) => p + 1)}
              >
                Next
              </Button>
            </div>
          </div>
        )}
      </Card>

      <CollaborationModal open={createOpen} onClose={() => setCreateOpen(false)} />
    </div>
  );
}
