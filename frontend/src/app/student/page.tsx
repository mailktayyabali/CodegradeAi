"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, KeyRound } from "lucide-react";
import { StatusBadge } from "@/components/StatusBadge";
import { useAuth } from "@/context/AuthContext";
import { ApiError, apiFetch } from "@/lib/api";
import type { StudentTestSummary } from "@/types/api";

export default function StudentDashboardPage() {
  const { user } = useAuth();
  const [tests, setTests] = useState<StudentTestSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [accessCode, setAccessCode] = useState("");
  const [accessPassword, setAccessPassword] = useState("");
  const [joining, setJoining] = useState(false);

  const loadTests = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<StudentTestSummary[]>("/api/student/tests");
      setTests(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load tests.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadTests();
  }, [loadTests]);

  async function handleJoin(e: React.FormEvent) {
    e.preventDefault();
    if (!accessCode.trim()) return;
    setJoining(true);
    setError(null);
    try {
      await apiFetch<StudentTestSummary>("/api/student/tests/join", {
        method: "POST",
        body: {
          access_code: accessCode.trim().toUpperCase(),
          access_password: accessPassword || undefined,
        },
      });
      setAccessCode("");
      setAccessPassword("");
      await loadTests();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to join test.");
    } finally {
      setJoining(false);
    }
  }

  function renderStatus(t: StudentTestSummary) {
    const now = new Date(t.server_time).getTime();
    const opens = new Date(t.opens_at).getTime();
    const closes = new Date(t.closes_at).getTime();
    if (t.enrollment.submitted_at) {
      return <StatusBadge label={t.enrollment.auto_submitted ? "AUTO-SUBMITTED" : "SUBMITTED"} tone="info" />;
    }
    if (now < opens) return <StatusBadge label="UPCOMING" tone="warning" />;
    if (now > closes) return <StatusBadge label="CLOSED" tone="neutral" />;
    if (t.enrollment.started_at) return <StatusBadge label="IN PROGRESS" tone="success" />;
    return <StatusBadge label="OPEN" tone="success" />;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Welcome, {user?.full_name}</h1>
        <p className="text-xs text-slate-500">
          View assigned assessments or join a timed coding test with an access code.
        </p>
      </div>

      <form
        onSubmit={handleJoin}
        className="flex flex-wrap items-end gap-3 rounded-xl border border-slate-200 bg-white p-4"
      >
        <div className="min-w-[180px] flex-1">
          <label className="block text-xs font-medium text-slate-700">Access Code</label>
          <input
            type="text"
            value={accessCode}
            onChange={(e) => setAccessCode(e.target.value.toUpperCase())}
            placeholder="e.g. AB12CD34"
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs uppercase"
            required
          />
        </div>
        <div className="min-w-[180px] flex-1">
          <label className="block text-xs font-medium text-slate-700">
            Access Password (if required)
          </label>
          <input
            type="password"
            value={accessPassword}
            onChange={(e) => setAccessPassword(e.target.value)}
            placeholder="Optional"
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
          />
        </div>
        <button
          type="submit"
          disabled={joining}
          className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
        >
          <KeyRound className="h-3.5 w-3.5" />
          {joining ? "Joining..." : "Join Test"}
        </button>
      </form>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <p className="text-xs text-slate-500">Loading assigned tests...</p>
      ) : tests.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-6 text-xs text-slate-500">
          No tests assigned yet. Enter an access code above to join an open test.
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {tests.map((t) => (
            <div
              key={t.id}
              className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <h2 className="text-sm font-semibold text-slate-900">{t.title}</h2>
                  {renderStatus(t)}
                </div>
                <p className="mt-1 line-clamp-2 text-xs text-slate-600">{t.description || "Timed coding assessment"}</p>
                <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 font-mono text-[11px] text-slate-500">
                  <span>{t.problem_count} problem(s)</span>
                  <span>{t.duration_minutes} min</span>
                  <span>Closes: {new Date(t.closes_at).toLocaleString()}</span>
                </div>
              </div>
              <Link
                href={`/student/tests/${t.id}`}
                className="mt-4 inline-flex items-center gap-1.5 text-xs font-semibold text-slate-900 hover:underline"
              >
                {t.enrollment.started_at && !t.enrollment.submitted_at ? "Resume Test" : "Open Test"}{" "}
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
