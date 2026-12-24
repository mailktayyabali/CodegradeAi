"use client";

import React, { useEffect, useState } from "react";
import { StatusBadge } from "@/components/StatusBadge";
import { ApiError, apiFetch } from "@/lib/api";
import type { PaginatedResponse, ProblemSummary } from "@/types/api";

export default function AdminProblemsOverviewPage() {
  const [items, setItems] = useState<ProblemSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void apiFetch<PaginatedResponse<ProblemSummary>>("/api/problems?page=1&page_size=50")
      .then((res) => {
        setItems(res.items);
        setTotal(res.total);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Failed to load problems."));
  }, []);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold text-slate-900">All Problems (Read-Only)</h1>
        <p className="text-xs text-slate-500">
          Platform-wide question bank visibility for administrators ({total} total).
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">
          {error}
        </div>
      )}

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-200 bg-slate-50 font-semibold text-slate-600">
            <tr>
              <th className="px-4 py-3">Problem</th>
              <th className="px-4 py-3">Difficulty</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Cases</th>
              <th className="px-4 py-3">Verified</th>
              <th className="px-4 py-3">Limits</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                  No problems authored yet.
                </td>
              </tr>
            ) : (
              items.map((p) => (
                <tr key={p.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3">
                    <p className="font-semibold text-slate-900">{p.title}</p>
                    <p className="font-mono text-[11px] text-slate-500">{p.slug}</p>
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge label={p.difficulty} tone="neutral" />
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge
                      label={p.status}
                      tone={p.status === "PUBLISHED" ? "success" : "info"}
                    />
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px]">
                    {p.public_case_count} pub / {p.hidden_case_count} hid
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge
                      label={p.is_reference_verified ? "YES" : "NO"}
                      tone={p.is_reference_verified ? "success" : "warning"}
                    />
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-slate-600">
                    {p.time_limit_ms}ms / {p.memory_limit_mb}MB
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
