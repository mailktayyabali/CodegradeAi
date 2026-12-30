"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Plus } from "lucide-react";
import { StatusBadge } from "@/components/StatusBadge";
import { ApiError, apiFetch } from "@/lib/api";
import type { PaginatedResponse, TestSummary } from "@/types/api";

export default function TeacherTestsPage() {
  const [tests, setTests] = useState<TestSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<PaginatedResponse<TestSummary>>("/api/tests?page_size=50");
      setTests(data.items);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load tests.");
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
          <h1 className="text-xl font-bold text-slate-900">Timed Tests</h1>
          <p className="text-xs text-slate-500">
            Create scheduled assessments, share access codes, and monitor live drafts & integrity events.
          </p>
        </div>
        <Link
          href="/teacher/tests/new"
          className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
        >
          <Plus className="h-3.5 w-3.5" />
          New Timed Test
        </Link>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <p className="text-xs text-slate-500">Loading tests...</p>
      ) : tests.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-6 text-xs text-slate-500">
          No timed tests created yet.
        </div>
      ) : (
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
                <th className="px-4 py-3"></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {tests.map((t) => (
                <tr key={t.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-medium text-slate-900">{t.title}</td>
                  <td className="px-4 py-3 font-mono text-slate-700">
                    {t.access_code}{" "}
                    {t.has_access_password && <StatusBadge label="LOCKED" tone="warning" />}
                  </td>
                  <td className="px-4 py-3 text-[11px] text-slate-600">
                    {new Date(t.opens_at).toLocaleString()} – {new Date(t.closes_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3 font-mono text-slate-700">{t.duration_minutes}m</td>
                  <td className="px-4 py-3 font-mono text-slate-700">{t.problem_count}</td>
                  <td className="px-4 py-3 font-mono text-slate-700">{t.enrollment_count}</td>
                  <td className="px-4 py-3 text-right">
                    <Link
                      href={`/teacher/tests/${t.id}`}
                      className="inline-flex items-center gap-1 font-semibold text-slate-900 hover:underline"
                    >
                      Manage <ArrowRight className="h-3 w-3" />
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
