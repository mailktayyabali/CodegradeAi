"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Archive, Edit3, Plus, Search } from "lucide-react";
import { StatusBadge } from "@/components/StatusBadge";
import { ApiError, apiFetch } from "@/lib/api";
import type { PaginatedResponse, ProblemSummary } from "@/types/api";

export default function TeacherProblemsPage() {
  const [items, setItems] = useState<ProblemSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [diffFilter, setDiffFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    const params = new URLSearchParams({ page: "1", page_size: "50" });
    if (search.trim()) params.set("search", search.trim());
    if (statusFilter) params.set("status", statusFilter);
    if (diffFilter) params.set("difficulty", diffFilter);
    try {
      const data = await apiFetch<PaginatedResponse<ProblemSummary>>(
        `/api/problems?${params.toString()}`
      );
      setItems(data.items);
      setTotal(data.total);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load problems.");
    } finally {
      setLoading(false);
    }
  }, [search, statusFilter, diffFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleArchive = async (problem: ProblemSummary) => {
    if (!window.confirm(`Archive "${problem.title}"?`)) return;
    try {
      await apiFetch(`/api/problems/${problem.id}/archive`, { method: "POST" });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to archive problem.");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Problem Bank</h1>
          <p className="text-xs text-slate-500">
            Reusable coding problems across tests ({total} total).
          </p>
        </div>
        <Link
          href="/teacher/problems/new"
          className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-medium text-white hover:bg-slate-800"
        >
          <Plus className="h-3.5 w-3.5" />
          New Problem
        </Link>
      </div>

      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-3.5">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by title or slug..."
            className="w-full rounded-lg border border-slate-200 py-1.5 pr-3 pl-9 text-xs text-slate-900 focus:border-slate-900 focus:outline-none"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-700"
        >
          <option value="">All statuses</option>
          <option value="DRAFT">DRAFT</option>
          <option value="PUBLISHED">PUBLISHED</option>
          <option value="ARCHIVED">ARCHIVED</option>
        </select>
        <select
          value={diffFilter}
          onChange={(e) => setDiffFilter(e.target.value)}
          className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-700"
        >
          <option value="">All difficulties</option>
          <option value="EASY">EASY</option>
          <option value="MEDIUM">MEDIUM</option>
          <option value="HARD">HARD</option>
        </select>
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
              <th className="px-4 py-3">Test Cases</th>
              <th className="px-4 py-3">Reference Gate</th>
              <th className="px-4 py-3">Limits</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {loading ? (
              <tr>
                <td colSpan={7} className="px-4 py-6 text-center text-slate-500">
                  Loading problem bank...
                </td>
              </tr>
            ) : items.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-6 text-center text-slate-500">
                  No problems yet. Click &ldquo;New Problem&rdquo; to author your first one.
                </td>
              </tr>
            ) : (
              items.map((p) => (
                <tr key={p.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3">
                    <Link
                      href={`/teacher/problems/${p.id}/edit`}
                      className="font-semibold text-slate-900 hover:underline"
                    >
                      {p.title}
                    </Link>
                    <p className="font-mono text-[11px] text-slate-500">
                      {p.slug}
                      {p.tags.length > 0 ? ` · ${p.tags.join(", ")}` : ""}
                    </p>
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge
                      label={p.difficulty}
                      tone={
                        p.difficulty === "EASY"
                          ? "success"
                          : p.difficulty === "HARD"
                            ? "danger"
                            : "warning"
                      }
                    />
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge
                      label={p.status}
                      tone={
                        p.status === "PUBLISHED"
                          ? "success"
                          : p.status === "ARCHIVED"
                            ? "neutral"
                            : "info"
                      }
                    />
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-slate-700">
                    {p.public_case_count} pub / {p.hidden_case_count} hid
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge
                      label={p.is_reference_verified ? "VERIFIED" : "UNVERIFIED"}
                      tone={p.is_reference_verified ? "success" : "warning"}
                    />
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-slate-600">
                    {p.time_limit_ms}ms / {p.memory_limit_mb}MB
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex items-center gap-2">
                      <Link
                        href={`/teacher/problems/${p.id}/edit`}
                        className="inline-flex items-center gap-1 rounded border border-slate-200 px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-100"
                      >
                        <Edit3 className="h-3 w-3" />
                        Edit
                      </Link>
                      {p.status !== "ARCHIVED" && (
                        <button
                          type="button"
                          onClick={() => handleArchive(p)}
                          className="inline-flex items-center gap-1 rounded border border-slate-200 px-2 py-1 text-[11px] text-slate-600 hover:bg-slate-100"
                          title="Archive problem"
                        >
                          <Archive className="h-3 w-3" />
                        </button>
                      )}
                    </div>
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
