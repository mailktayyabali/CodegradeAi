"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { RefreshCw, UserPlus } from "lucide-react";
import { StatusBadge } from "@/components/StatusBadge";
import { ApiError, apiFetch } from "@/lib/api";
import type {
  IntegrityEvent,
  LiveDraft,
  StaffSubmissionSummary,
  TestAssignResponse,
  TestDetail,
} from "@/types/api";

export default function TeacherTestDetailPage() {
  const params = useParams<{ id: string }>();
  const testId = params.id;
  const [test, setTest] = useState<TestDetail | null>(null);
  const [drafts, setDrafts] = useState<LiveDraft[]>([]);
  const [events, setEvents] = useState<IntegrityEvent[]>([]);
  const [submissions, setSubmissions] = useState<StaffSubmissionSummary[]>([]);
  const [tab, setTab] = useState<"submissions" | "drafts" | "integrity">("submissions");
  const [emailsText, setEmailsText] = useState("");
  const [assignMsg, setAssignMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [detail, draftRows, eventRows, subRows] = await Promise.all([
        apiFetch<TestDetail>(`/api/tests/${testId}`),
        apiFetch<LiveDraft[]>(`/api/tests/${testId}/drafts`),
        apiFetch<IntegrityEvent[]>(`/api/tests/${testId}/integrity-events`),
        apiFetch<StaffSubmissionSummary[]>(`/api/tests/${testId}/submissions`),
      ]);
      setTest(detail);
      setDrafts(draftRows);
      setEvents(eventRows);
      setSubmissions(subRows);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load test details.");
    } finally {
      setLoading(false);
    }
  }, [testId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function handleAssign(e: React.FormEvent) {
    e.preventDefault();
    const emails = emailsText
      .split(/[\s,;]+/)
      .map((s) => s.trim())
      .filter(Boolean);
    if (emails.length === 0) return;
    setAssignMsg(null);
    setError(null);
    try {
      const res = await apiFetch<TestAssignResponse>(`/api/tests/${testId}/assign`, {
        method: "POST",
        body: { student_emails: emails },
      });
      setAssignMsg(
        `Assigned: ${res.assigned_count}, Already enrolled: ${res.already_enrolled_count}` +
          (res.not_found_emails.length ? `, Not found: ${res.not_found_emails.join(", ")}` : "")
      );
      setEmailsText("");
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to assign students.");
    }
  }

  if (loading && !test) {
    return <p className="text-xs text-slate-500">Loading test console...</p>;
  }

  if (!test) {
    return <p className="text-xs text-rose-700">{error || "Test not found."}</p>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">{test.title}</h1>
          <p className="mt-1 font-mono text-xs text-slate-600">
            Access Code: <strong className="text-slate-900">{test.access_code}</strong> ·{" "}
            {test.duration_minutes} min · {test.enrollment_count} enrolled ·{" "}
            {test.allowed_languages.join(", ")}
          </p>
        </div>
        <button
          type="button"
          onClick={loadAll}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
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

      <form
        onSubmit={handleAssign}
        className="flex flex-wrap items-end gap-3 rounded-xl border border-slate-200 bg-white p-4"
      >
        <div className="min-w-[260px] flex-1">
          <label className="block text-xs font-medium text-slate-700">
            Assign Students by Email (comma, space, or newline separated)
          </label>
          <textarea
            rows={2}
            value={emailsText}
            onChange={(e) => setEmailsText(e.target.value)}
            placeholder="alice@example.com, bob@example.com"
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
          />
        </div>
        <button
          type="submit"
          className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
        >
          <UserPlus className="h-3.5 w-3.5" />
          Assign & Notify
        </button>
        {assignMsg && <p className="w-full text-xs text-emerald-700">{assignMsg}</p>}
      </form>

      <div className="flex gap-2 border-b border-slate-200">
        {(
          [
            ["submissions", `Submissions (${submissions.length})`],
            ["drafts", `Live Drafts (${drafts.length})`],
            ["integrity", `Integrity Events (${events.length})`],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setTab(key)}
            className={`border-b-2 px-4 py-2 text-xs font-semibold ${
              tab === key
                ? "border-slate-900 text-slate-900"
                : "border-transparent text-slate-500 hover:text-slate-700"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === "submissions" && (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase text-slate-500">
              <tr>
                <th className="px-4 py-2.5">Student</th>
                <th className="px-4 py-2.5">Problem</th>
                <th className="px-4 py-2.5">Lang</th>
                <th className="px-4 py-2.5">Verdict</th>
                <th className="px-4 py-2.5">Cases</th>
                <th className="px-4 py-2.5">Time / Mem</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {submissions.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                    No submissions yet.
                  </td>
                </tr>
              ) : (
                submissions.map((s) => (
                  <tr key={s.id}>
                    <td className="px-4 py-2.5">
                      <div className="font-medium text-slate-900">{s.student_name}</div>
                      <div className="text-[11px] text-slate-500">{s.student_email}</div>
                    </td>
                    <td className="px-4 py-2.5 text-slate-700">{s.problem_title}</td>
                    <td className="px-4 py-2.5 font-mono">{s.language}</td>
                    <td className="px-4 py-2.5">
                      <StatusBadge
                        label={s.verdict || s.status}
                        tone={
                          s.verdict === "AC"
                            ? "success"
                            : s.verdict
                            ? "danger"
                            : "warning"
                        }
                      />
                    </td>
                    <td className="px-4 py-2.5 font-mono">
                      {s.passed_count}/{s.total_count}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[11px] text-slate-600">
                      {s.peak_time_ms}ms · {s.peak_memory_kb}KB
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}

      {tab === "drafts" && (
        <div className="space-y-3">
          {drafts.length === 0 ? (
            <p className="rounded-xl border border-slate-200 bg-white p-6 text-xs text-slate-500">
              No autosaved student drafts yet.
            </p>
          ) : (
            drafts.map((d) => (
              <div
                key={`${d.student_id}-${d.problem_id}-${d.language}`}
                className="rounded-xl border border-slate-200 bg-white p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span>
                    <strong className="text-slate-900">{d.student_name}</strong> · {d.problem_title}{" "}
                    <span className="font-mono text-slate-500">({d.language})</span>
                  </span>
                  <span className="font-mono text-[11px] text-slate-500">
                    Updated {new Date(d.updated_at).toLocaleString()}
                  </span>
                </div>
                <pre className="mt-2 max-h-56 overflow-auto rounded-lg bg-slate-950 p-3 font-mono text-[11px] text-slate-100">
                  {d.source_code}
                </pre>
              </div>
            ))
          )}
        </div>
      )}

      {tab === "integrity" && (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase text-slate-500">
              <tr>
                <th className="px-4 py-2.5">Student</th>
                <th className="px-4 py-2.5">Event</th>
                <th className="px-4 py-2.5">Metadata</th>
                <th className="px-4 py-2.5">Occurred At</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {events.length === 0 ? (
                <tr>
                  <td colSpan={4} className="px-4 py-6 text-center text-slate-500">
                    No integrity events logged.
                  </td>
                </tr>
              ) : (
                events.map((ev) => (
                  <tr key={ev.id}>
                    <td className="px-4 py-2.5 font-medium text-slate-900">{ev.student_name}</td>
                    <td className="px-4 py-2.5">
                      <StatusBadge label={ev.event_type} tone="warning" />
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[11px] text-slate-600">
                      {ev.metadata_json ? JSON.stringify(ev.metadata_json) : "—"}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[11px] text-slate-500">
                      {new Date(ev.occurred_at).toLocaleString()}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
