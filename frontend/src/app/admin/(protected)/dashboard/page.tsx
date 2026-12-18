"use client";

import React, { useCallback, useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { StatusBadge } from "@/components/StatusBadge";
import { ApiError, apiFetch } from "@/lib/api";
import type { SystemStatusResponse } from "@/types/api";

export default function AdminDashboardPage() {
  const [status, setStatus] = useState<SystemStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<SystemStatusResponse>("/api/admin/system/status");
      setStatus(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load system status.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">System & Judging Monitor</h1>
          <p className="text-xs text-slate-500">
            Real-time health of PostgreSQL, Redis, Isolated Runner, workers, and user totals.
          </p>
        </div>
        <button
          type="button"
          onClick={load}
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">
          {error}
        </div>
      )}

      {status && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {Object.entries(status.health.components).map(([name, info]) => (
              <div key={name} className="rounded-xl border border-slate-200 bg-white p-4">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    {name}
                  </span>
                  <StatusBadge
                    label={info.status.toUpperCase()}
                    tone={info.status === "ok" ? "success" : "danger"}
                  />
                </div>
                <p className="mt-2 truncate font-mono text-xs text-slate-600">
                  {info.detail ? info.detail : "Responding normally"}
                </p>
              </div>
            ))}

            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Workers
                </span>
                <StatusBadge
                  label={`${status.active_workers.length} ACTIVE`}
                  tone={status.active_workers.length > 0 ? "success" : "warning"}
                />
              </div>
              <p className="mt-2 truncate font-mono text-xs text-slate-600">
                {status.active_workers.length > 0
                  ? status.active_workers.join(", ")
                  : "No active worker heartbeats"}
              </p>
            </div>
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <h2 className="text-sm font-semibold text-slate-900">Accounts by Role</h2>
              <dl className="mt-4 space-y-2.5 text-xs">
                {Object.entries(status.users_by_role).map(([role, count]) => (
                  <div key={role} className="flex items-center justify-between">
                    <dt className="font-mono text-slate-600">{role}</dt>
                    <dd className="font-mono text-sm font-semibold text-slate-900">{count}</dd>
                  </div>
                ))}
              </dl>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <h2 className="text-sm font-semibold text-slate-900">Background Email Queue</h2>
              <dl className="mt-4 space-y-2.5 text-xs">
                {Object.entries(status.email_counts).map(([key, count]) => (
                  <div key={key} className="flex items-center justify-between">
                    <dt className="font-mono text-slate-600">{key}</dt>
                    <dd className="font-mono text-sm font-semibold text-slate-900">{count}</dd>
                  </div>
                ))}
              </dl>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <h2 className="text-sm font-semibold text-slate-900">Judging Queue (Phase 2)</h2>
              <dl className="mt-4 space-y-2.5 text-xs">
                <div className="flex items-center justify-between">
                  <dt className="font-mono text-slate-600">QUEUED</dt>
                  <dd className="font-mono text-sm font-semibold text-slate-900">
                    {status.judging_queue.queued}
                  </dd>
                </div>
                <div className="flex items-center justify-between">
                  <dt className="font-mono text-slate-600">RUNNING</dt>
                  <dd className="font-mono text-sm font-semibold text-slate-900">
                    {status.judging_queue.running}
                  </dd>
                </div>
                <div className="flex items-center justify-between">
                  <dt className="font-mono text-slate-600">FAILED</dt>
                  <dd className="font-mono text-sm font-semibold text-slate-900">
                    {status.judging_queue.failed}
                  </dd>
                </div>
              </dl>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
