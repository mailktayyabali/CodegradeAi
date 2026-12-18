"use client";

import React, { useCallback, useEffect, useState } from "react";
import { RotateCw } from "lucide-react";
import { StatusBadge } from "@/components/StatusBadge";
import { apiFetch } from "@/lib/api";
import type { EmailLog, PaginatedResponse } from "@/types/api";

export default function AdminEmailLogsPage() {
  const [logs, setLogs] = useState<EmailLog[]>([]);
  const [total, setTotal] = useState(0);
  const [statusFilter, setStatusFilter] = useState("");

  const loadEmails = useCallback(async () => {
    const params = new URLSearchParams({ page: "1", page_size: "50" });
    if (statusFilter) params.set("status", statusFilter);
    const data = await apiFetch<PaginatedResponse<EmailLog>>(
      `/api/admin/email-logs?${params.toString()}`
    );
    setLogs(data.items);
    setTotal(data.total);
  }, [statusFilter]);

  useEffect(() => {
    void loadEmails();
  }, [loadEmails]);

  const handleRetry = async (id: string) => {
    await apiFetch(`/api/admin/email-logs/${id}/retry`, { method: "POST" });
    await loadEmails();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Email Delivery Logs</h1>
          <p className="text-xs text-slate-500">
            Background SMTP queue & retry history ({total} messages). Dev catcher UI:{" "}
            <span className="font-mono font-semibold">http://localhost:8025</span>
          </p>
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-700"
        >
          <option value="">All statuses</option>
          <option value="QUEUED">QUEUED</option>
          <option value="SENT">SENT</option>
          <option value="FAILED">FAILED</option>
        </select>
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-200 bg-slate-50 font-semibold text-slate-600">
            <tr>
              <th className="px-4 py-3">Recipient</th>
              <th className="px-4 py-3">Template & Subject</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Attempts</th>
              <th className="px-4 py-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {logs.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-center text-slate-500">
                  No emails logged yet.
                </td>
              </tr>
            ) : (
              logs.map((row) => (
                <tr key={row.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-mono text-[11px] text-slate-800">
                    {row.recipient_email}
                  </td>
                  <td className="px-4 py-3">
                    <p className="font-medium text-slate-900">{row.subject}</p>
                    <p className="font-mono text-[11px] text-slate-500">{row.template_type}</p>
                    {row.last_error && (
                      <p className="mt-1 font-mono text-[11px] text-rose-600">{row.last_error}</p>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge
                      label={row.status}
                      tone={
                        row.status === "SENT"
                          ? "success"
                          : row.status === "FAILED"
                            ? "danger"
                            : "warning"
                      }
                    />
                  </td>
                  <td className="px-4 py-3 font-mono">
                    {row.attempt_count}/{row.max_attempts}
                  </td>
                  <td className="px-4 py-3 text-right">
                    {row.status !== "SENT" && (
                      <button
                        type="button"
                        onClick={() => handleRetry(row.id)}
                        className="inline-flex items-center gap-1 rounded border border-slate-200 px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-100"
                      >
                        <RotateCw className="h-3 w-3" />
                        Retry
                      </button>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
