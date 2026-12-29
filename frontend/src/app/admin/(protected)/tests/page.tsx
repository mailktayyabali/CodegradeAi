"use client";

import React, { useCallback, useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { StatusBadge } from "@/components/StatusBadge";
import { ApiError, apiFetch } from "@/lib/api";
import type { PaginatedResponse, TestSummary } from "@/types/api";

export default function AdminTestsOverviewPage() {
  const [tests, setTests] = useState<TestSummary[]>([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = search.trim() ? `?search=${encodeURIComponent(search.trim())}&page_size=100` : "?page_size=100";
      const data = await apiFetch<PaginatedResponse<TestSummary>>(`/api/tests${qs}`);
      setTests(data.items);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load tests.");
    } finally {
      setLoading(false);
    }
  }, [search]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Tests Overview (Read-Only)</h1>
          <p className="text-xs text-slate-500">
            Global read-only audit of all scheduled assessments across instructors.
          </p>
        </div>
        <button
          type="button"
          onClick={load}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      <input
        type="text"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        placeholder="Filter tests by title..."
        className="w-full max-w-sm rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
      />

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">
          {error}
        </div>
      )}

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Title</th>
              <th className="px-4 py-3">Access Code</th>
              <th className="px-4 py-3">Window</th>
              <th className="px-4 py-3">Duration</th>
              <th className="px-4 py-3">Problems</th>
              <th className="px-4 py-3">Enrolled</th>
              <th className="px-4 py-3">Results</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {loading ? (
              <tr>
                <td colSpan={7} className="px-4 py-6 text-center text-slate-500">
                  Loading tests...
                </td>
              </tr>
            ) : tests.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-6 text-center text-slate-500">
                  No tests found.
                </td>
              </tr>
            ) : (
              tests.map((t) => (
                <tr key={t.id}>
                  <td className="px-4 py-3 font-medium text-slate-900">{t.title}</td>
                  <td className="px-4 py-3 font-mono text-slate-700">{t.access_code}</td>
                  <td className="px-4 py-3 text-[11px] text-slate-600">
                    {new Date(t.opens_at).toLocaleString()} – {new Date(t.closes_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3 font-mono">{t.duration_minutes}m</td>
                  <td className="px-4 py-3 font-mono">{t.problem_count}</td>
                  <td className="px-4 py-3 font-mono">{t.enrollment_count}</td>
                  <td className="px-4 py-3">
                    <StatusBadge
                      label={t.results_released_at ? "RELEASED" : "HIDDEN"}
                      tone={t.results_released_at ? "success" : "neutral"}
                    />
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
