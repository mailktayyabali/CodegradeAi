"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { StatusBadge } from "@/components/StatusBadge";
import { ReferenceSolutionTab } from "@/components/teacher/problem-editor/ReferenceSolutionTab";
import { StarterCodeTab } from "@/components/teacher/problem-editor/StarterCodeTab";
import { StatementTab } from "@/components/teacher/problem-editor/StatementTab";
import { TestCasesTab } from "@/components/teacher/problem-editor/TestCasesTab";
import { ApiError, apiFetch } from "@/lib/api";
import type { AuthoringLimits, StaffProblemDetail } from "@/types/api";

type TabKey = "statement" | "starter" | "tests" | "reference";

export default function EditProblemPage() {
  const params = useParams<{ id: string }>();
  const problemId = params.id;

  const [tab, setTab] = useState<TabKey>("statement");
  const [problem, setProblem] = useState<StaffProblemDetail | null>(null);
  const [limits, setLimits] = useState<AuthoringLimits | null>(null);
  const [loading, setLoading] = useState(true);
  const [banner, setBanner] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [p, lim] = await Promise.all([
        apiFetch<StaffProblemDetail>(`/api/problems/${problemId}`),
        apiFetch<AuthoringLimits>("/api/problems/meta/limits"),
      ]);
      setProblem(p);
      setLimits(lim);
    } catch (err) {
      setBanner({
        tone: "error",
        text: err instanceof ApiError ? err.message : "Failed to load problem.",
      });
    } finally {
      setLoading(false);
    }
  }, [problemId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  if (loading || !problem) {
    return <div className="text-xs text-slate-500">Loading problem workspace...</div>;
  }

  const enabledLangs = limits?.enabled_languages ?? ["python", "cpp", "c", "java", "javascript"];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-bold text-slate-900">{problem.title}</h1>
            <StatusBadge
              label={problem.status}
              tone={
                problem.status === "PUBLISHED"
                  ? "success"
                  : problem.status === "ARCHIVED"
                    ? "neutral"
                    : "info"
              }
            />
            <StatusBadge
              label={problem.reference_verified_at ? "REF VERIFIED" : "UNVERIFIED"}
              tone={problem.reference_verified_at ? "success" : "warning"}
            />
          </div>
          <p className="mt-1 font-mono text-xs text-slate-500">
            {problem.public_case_count} public (min 2) · {problem.hidden_case_count} hidden (min 8)
          </p>
        </div>
        <Link
          href="/teacher/problems"
          className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
        >
          &larr; Problem Bank
        </Link>
      </div>

      {banner && (
        <div
          className={`rounded-lg border px-4 py-3 text-xs ${
            banner.tone === "success"
              ? "border-emerald-200 bg-emerald-50 text-emerald-800"
              : "border-rose-200 bg-rose-50 text-rose-700"
          }`}
        >
          {banner.text}
        </div>
      )}

      <div className="flex flex-wrap gap-1 border-b border-slate-200">
        {(
          [
            ["statement", "Statement & Settings"],
            ["starter", `Starter Code (${problem.starter_codes.length})`],
            ["tests", `Test Cases (${problem.test_cases.length})`],
            ["reference", "Reference & Publish Gate"],
          ] as [TabKey, string][]
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setTab(key)}
            className={`border-b-2 px-4 py-2.5 text-xs font-semibold transition-colors ${
              tab === key
                ? "border-slate-900 text-slate-900"
                : "border-transparent text-slate-500 hover:text-slate-800"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === "statement" && (
        <StatementTab
          key={problem.updated_at}
          problem={problem}
          limits={limits}
          onUpdated={setProblem}
          onBanner={setBanner}
        />
      )}
      {tab === "starter" && (
        <StarterCodeTab
          problem={problem}
          enabledLangs={enabledLangs}
          onReload={loadAll}
          onBanner={setBanner}
        />
      )}
      {tab === "tests" && (
        <TestCasesTab problem={problem} onReload={loadAll} onBanner={setBanner} />
      )}
      {tab === "reference" && (
        <ReferenceSolutionTab
          key={problem.reference_solution?.updated_at ?? "none"}
          problem={problem}
          enabledLangs={enabledLangs}
          onUpdated={setProblem}
          onReload={loadAll}
          onBanner={setBanner}
        />
      )}
    </div>
  );
}
