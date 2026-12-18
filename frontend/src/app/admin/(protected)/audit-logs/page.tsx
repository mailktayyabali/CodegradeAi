"use client";

import React, { useCallback, useEffect, useState } from "react";
import { StatusBadge } from "@/components/StatusBadge";
import { apiFetch } from "@/lib/api";
import type { AuditLog, PaginatedResponse } from "@/types/api";

export default function AdminAuditLogsPage() {
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [total, setTotal] = useState(0);
  const [actionFilter, setActionFilter] = useState("");
  const [actorFilter, setActorFilter] = useState("");

  const loadLogs = useCallback(async () => {
    const params = new URLSearchParams({ page: "1", page_size: "50" });
    if (actionFilter.trim()) params.set("action", actionFilter.trim());
    if (actorFilter.trim()) params.set("actor_email", actorFilter.trim());
    const data = await apiFetch<PaginatedResponse<AuditLog>>(
      `/api/admin/audit-logs?${params.toString()}`
    );
    setLogs(data.items);
    setTotal(data.total);
  }, [actionFilter, actorFilter]);

  useEffect(() => {
    void loadLogs();
  }, [loadLogs]);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Security Audit Log</h1>
        <p className="text-xs text-slate-500">
          Immutable log of logins, account mutations, lockouts, and platform configuration changes (
          {total} events).
        </p>
      </div>

      <div className="flex flex-wrap gap-3 rounded-xl border border-slate-200 bg-white p-3.5">
        <input
          type="text"
          value={actionFilter}
          onChange={(e) => setActionFilter(e.target.value)}
          placeholder="Filter by action (e.g., USER_CREATED)..."
          className="min-w-[220px] flex-1 rounded-lg border border-slate-200 px-3 py-1.5 font-mono text-xs"
        />
        <input
          type="text"
          value={actorFilter}
          onChange={(e) => setActorFilter(e.target.value)}
          placeholder="Filter by actor email..."
          className="min-w-[220px] flex-1 rounded-lg border border-slate-200 px-3 py-1.5 font-mono text-xs"
        />
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-200 bg-slate-50 font-semibold text-slate-600">
            <tr>
              <th className="px-4 py-3">Timestamp (UTC)</th>
              <th className="px-4 py-3">Action</th>
              <th className="px-4 py-3">Actor</th>
              <th className="px-4 py-3">Target</th>
              <th className="px-4 py-3">IP & Metadata</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {logs.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-center text-slate-500">
                  No audit events recorded yet.
                </td>
              </tr>
            ) : (
              logs.map((entry) => (
                <tr key={entry.id} className="hover:bg-slate-50">
                  <td className="px-4 py-2.5 font-mono text-[11px] text-slate-500">
                    {new Date(entry.created_at).toISOString().replace("T", " ").slice(0, 19)}
                  </td>
                  <td className="px-4 py-2.5">
                    <StatusBadge
                      label={entry.action}
                      tone={
                        entry.action.includes("FAILED") ||
                        entry.action.includes("LOCKOUT") ||
                        entry.action.includes("DENIED")
                          ? "danger"
                          : "neutral"
                      }
                    />
                  </td>
                  <td className="px-4 py-2.5 font-mono text-[11px] text-slate-700">
                    {entry.actor_email || "system"}
                  </td>
                  <td className="px-4 py-2.5 font-mono text-[11px] text-slate-600">
                    {entry.target_type ? `${entry.target_type}:${entry.target_id || ""}` : "-"}
                  </td>
                  <td className="px-4 py-2.5 font-mono text-[11px] text-slate-500">
                    <span>{entry.ip_address || "-"}</span>
                    {entry.metadata_json && (
                      <span className="ml-2 text-slate-400">
                        {JSON.stringify(entry.metadata_json)}
                      </span>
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
