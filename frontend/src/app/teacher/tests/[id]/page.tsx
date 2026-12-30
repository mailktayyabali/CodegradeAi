"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { RefreshCw, UserPlus } from "lucide-react";
import { StatusBadge } from "@/components/StatusBadge";
import { ApiError, apiFetch } from "@/lib/api";
import type {
  AIEvaluation,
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
  const [selectedAiEval, setSelectedAiEval] = useState<AIEvaluation | null>(null);
  const [loadingAi, setLoadingAi] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  async function inspectAiEval(submissionId: string) {
    setLoadingAi(true);
    setError(null);
    try {
      const data = await apiFetch<AIEvaluation>(
        `/api/tests/${testId}/submissions/${submissionId}/ai-evaluation`
      );
      setSelectedAiEval(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No AI evaluation available yet.");
    } finally {
      setLoadingAi(false);
    }
  }

  async function retryAiEval(submissionId: string) {
    setLoadingAi(true);
    setError(null);
    try {
      const data = await apiFetch<AIEvaluation>(
        `/api/tests/${testId}/submissions/${submissionId}/ai-retry`,
        { method: "POST" }
      );
      setSelectedAiEval(data);
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to retry AI evaluation.");
    } finally {
      setLoadingAi(false);
    }
  }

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
        <div className="space-y-4">
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-2.5">Student</th>
                  <th className="px-4 py-2.5">Problem</th>
                  <th className="px-4 py-2.5">Lang</th>
                  <th className="px-4 py-2.5">Verdict</th>
                  <th className="px-4 py-2.5">Cases</th>
                  <th className="px-4 py-2.5">AI Judge</th>
                  <th className="px-4 py-2.5">Time / Mem</th>
                  <th className="px-4 py-2.5 text-right">Inspect</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {submissions.length === 0 ? (
                  <tr>
                    <td colSpan={8} className="px-4 py-6 text-center text-slate-500">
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
                        <div className="flex flex-wrap items-center gap-1">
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
                          {s.flagged_for_review && (
                            <StatusBadge label={s.flag_reason || "FLAGGED"} tone="warning" />
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-2.5 font-mono">
                        {s.passed_count}/{s.total_count}
                      </td>
                      <td className="px-4 py-2.5">
                        {s.ai_status ? (
                          <StatusBadge
                            label={
                              s.ai_status === "COMPLETED" && s.ai_score !== null && s.ai_score !== undefined
                                ? `${s.ai_assessment || "DONE"} (${Math.round(s.ai_score)})`
                                : s.ai_status
                            }
                            tone={
                              s.ai_status === "COMPLETED"
                                ? s.ai_assessment === "likely_correct"
                                  ? "success"
                                  : "warning"
                                : s.ai_status === "UNAVAILABLE"
                                ? "danger"
                                : "neutral"
                            }
                          />
                        ) : (
                          <span className="text-[11px] text-slate-400">—</span>
                        )}
                      </td>
                      <td className="px-4 py-2.5 font-mono text-[11px] text-slate-600">
                        {s.peak_time_ms}ms · {s.peak_memory_kb}KB
                      </td>
                      <td className="px-4 py-2.5 text-right">
                        <button
                          type="button"
                          onClick={() => void inspectAiEval(s.id)}
                          disabled={loadingAi || !s.ai_status}
                          className="rounded border border-slate-200 px-2 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-40"
                        >
                          AI Details
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {selectedAiEval && (
            <div className="space-y-3 rounded-xl border border-indigo-200 bg-indigo-50/40 p-4 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <strong className="text-slate-900">AI Second Judge</strong>
                  <StatusBadge label={selectedAiEval.status} tone="info" />
                  {selectedAiEval.flagged_for_review && (
                    <StatusBadge
                      label={selectedAiEval.flag_reason || "REVIEW FLAGGED"}
                      tone="warning"
                    />
                  )}
                  <span className="font-mono text-[11px] text-slate-500">
                    {selectedAiEval.model_name || "—"} · {selectedAiEval.prompt_version} ·{" "}
                    {selectedAiEval.latency_ms}ms · attempts={selectedAiEval.attempt_count}
                  </span>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => void retryAiEval(selectedAiEval.submission_id)}
                    disabled={loadingAi}
                    className="rounded border border-indigo-300 bg-white px-2.5 py-1 text-[11px] font-medium text-indigo-700 hover:bg-indigo-50 disabled:opacity-50"
                  >
                    Re-run AI Judge
                  </button>
                  <button
                    type="button"
                    onClick={() => setSelectedAiEval(null)}
                    className="rounded border border-slate-200 bg-white px-2.5 py-1 text-[11px] text-slate-600 hover:bg-slate-100"
                  >
                    Close
                  </button>
                </div>
              </div>
              {selectedAiEval.error_message && (
                <div className="rounded border border-rose-200 bg-rose-50 p-2 text-[11px] text-rose-700">
                  {selectedAiEval.error_message}
                </div>
              )}
              <div className="grid gap-3 md:grid-cols-3">
                <div className="rounded border border-slate-200 bg-white p-2.5">
                  <div className="text-[11px] text-slate-500">Assessment / Score</div>
                  <div className="font-semibold text-slate-900">
                    {selectedAiEval.assessment || "—"} /{" "}
                    {selectedAiEval.score !== null ? `${selectedAiEval.score}` : "—"}
                  </div>
                </div>
                <div className="rounded border border-slate-200 bg-white p-2.5">
                  <div className="text-[11px] text-slate-500">Complexity</div>
                  <div className="font-mono text-slate-900">
                    T: {selectedAiEval.time_complexity || "—"} · S:{" "}
                    {selectedAiEval.space_complexity || "—"}
                  </div>
                </div>
                <div className="rounded border border-slate-200 bg-white p-2.5">
                  <div className="text-[11px] text-slate-500">Confidence</div>
                  <div className="font-mono text-slate-900">
                    {selectedAiEval.confidence !== null
                      ? `${Math.round(selectedAiEval.confidence * 100)}%`
                      : "—"}
                  </div>
                </div>
              </div>
              <p className="rounded border border-slate-200 bg-white p-2.5 text-slate-700">
                {selectedAiEval.reasoning || "No reasoning recorded."}
              </p>
              {selectedAiEval.detected_issues.length > 0 && (
                <div className="space-y-1">
                  <div className="font-semibold text-slate-800">Detected Issues</div>
                  {selectedAiEval.detected_issues.map((issue, idx) => (
                    <div
                      key={`${issue.category}-${idx}`}
                      className="flex items-start gap-2 rounded border border-amber-200 bg-amber-50 p-2 text-[11px]"
                    >
                      <StatusBadge label={`${issue.severity}: ${issue.category}`} tone="warning" />
                      <span className="text-slate-700">{issue.description}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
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
