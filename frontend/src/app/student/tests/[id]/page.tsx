"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { ShieldAlert } from "lucide-react";
import { StatusBadge } from "@/components/StatusBadge";
import { ApiError, apiFetch } from "@/lib/api";
import type { StudentTestDetail } from "@/types/api";

export default function StudentTestBriefingPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const testId = params.id;
  const [test, setTest] = useState<StudentTestDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<StudentTestDetail>(`/api/student/tests/${testId}`);
      setTest(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to load test.");
    } finally {
      setLoading(false);
    }
  }, [testId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleStartOrResume() {
    if (!test) return;
    if (test.enrollment.started_at && !test.enrollment.submitted_at) {
      router.push(`/student/tests/${testId}/solve`);
      return;
    }
    setStarting(true);
    setError(null);
    try {
      await apiFetch(`/api/student/tests/${testId}/start`, { method: "POST" });
      router.push(`/student/tests/${testId}/solve`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not start test.");
    } finally {
      setStarting(false);
    }
  }

  if (loading) return <p className="text-xs text-slate-500">Loading test briefing...</p>;
  if (!test) return <p className="text-xs text-rose-700">{error || "Test not found."}</p>;

  const now = new Date(test.server_time).getTime();
  const notOpen = now < new Date(test.opens_at).getTime();
  const finished = Boolean(test.enrollment.submitted_at);

  return (
    <div className="max-w-3xl space-y-5">
      <div className="rounded-xl border border-slate-200 bg-white p-6">
        <h1 className="text-xl font-bold text-slate-900">{test.title}</h1>
        <p className="mt-2 whitespace-pre-wrap text-xs text-slate-600">
          {test.description || "Read all problem statements carefully before submitting."}
        </p>

        <div className="mt-4 flex flex-wrap gap-3 font-mono text-[11px] text-slate-600">
          <span>Duration: {test.duration_minutes} min</span>
          <span>Max submissions/problem: {test.max_submissions_per_problem}</span>
          <span>Languages: {test.allowed_languages.join(", ")}</span>
        </div>
      </div>

      <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
        <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
        <div>
          <p className="font-semibold">Integrity Monitoring Notice</p>
          <p className="mt-1">
            During this assessment, tab switches, window focus loss, paste length/timestamps, and
            fullscreen exits are logged for instructor review. Your timer is controlled by the
            server clock and saved drafts are automatically submitted when time expires.
          </p>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">
          {error}
        </div>
      )}

      {finished ? (
        <div className="rounded-xl border border-slate-200 bg-white p-5 text-xs text-slate-700">
          <StatusBadge
            label={test.enrollment.auto_submitted ? "AUTO-SUBMITTED" : "SUBMITTED"}
            tone="info"
          />
          <p className="mt-2">
            Your attempt ended at {new Date(test.enrollment.submitted_at!).toLocaleString()}.
          </p>
        </div>
      ) : (
        <button
          type="button"
          disabled={starting || notOpen}
          onClick={handleStartOrResume}
          className="rounded-lg bg-slate-900 px-5 py-2.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
        >
          {notOpen
            ? `Opens at ${new Date(test.opens_at).toLocaleString()}`
            : test.enrollment.started_at
            ? "Resume Solving"
            : "Start Timed Test"}
        </button>
      )}
    </div>
  );
}
