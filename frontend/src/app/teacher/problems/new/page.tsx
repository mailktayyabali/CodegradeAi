"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { MarkdownPreview } from "@/components/MarkdownPreview";
import { ApiError, apiFetch } from "@/lib/api";
import type {
  AuthoringLimits,
  ComparisonMode,
  ProblemDifficulty,
  StaffProblemDetail,
} from "@/types/api";

export default function NewProblemPage() {
  const router = useRouter();
  const [limits, setLimits] = useState<AuthoringLimits | null>(null);

  const [title, setTitle] = useState("");
  const [statementMd, setStatementMd] = useState(
    "## Problem Statement\n\nRead two integers and print their sum."
  );
  const [inputFormatMd, setInputFormatMd] = useState("Two space-separated integers `a` and `b`.");
  const [outputFormatMd, setOutputFormatMd] = useState("A single integer `a + b`.");
  const [constraintsMd, setConstraintsMd] = useState("- `-10^9 <= a, b <= 10^9`");
  const [difficulty, setDifficulty] = useState<ProblemDifficulty>("MEDIUM");
  const [tagsText, setTagsText] = useState("arrays, math");
  const [timeLimitMs, setTimeLimitMs] = useState(2000);
  const [memoryLimitMb, setMemoryLimitMb] = useState(256);
  const [totalMarks, setTotalMarks] = useState(100);
  const [comparisonMode, setComparisonMode] = useState<ComparisonMode>(
    "IGNORE_TRAILING_WHITESPACE"
  );
  const [aiWeightPercent, setAiWeightPercent] = useState(20);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    void apiFetch<AuthoringLimits>("/api/problems/meta/limits")
      .then(setLimits)
      .catch(() => null);
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const created = await apiFetch<StaffProblemDetail>("/api/problems", {
        method: "POST",
        body: {
          title,
          statement_md: statementMd,
          input_format_md: inputFormatMd,
          output_format_md: outputFormatMd,
          constraints_md: constraintsMd,
          difficulty,
          tags: tagsText
            .split(",")
            .map((t) => t.trim())
            .filter(Boolean),
          time_limit_ms: timeLimitMs,
          memory_limit_mb: memoryLimitMb,
          total_marks: totalMarks,
          comparison_mode: comparisonMode,
          ai_weight_percent: aiWeightPercent,
        },
      });
      router.push(`/teacher/problems/${created.id}/edit`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create problem.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-5xl space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Create Draft Problem</h1>
          <p className="text-xs text-slate-500">
            Save the draft first, then add starter code, public/hidden test cases, and verify your
            reference solution.
          </p>
        </div>
        <Link
          href="/teacher/problems"
          className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
        >
          Back to Bank
        </Link>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-5 rounded-xl border border-slate-200 bg-white p-6">
        <div className="grid gap-4 sm:grid-cols-3">
          <div className="sm:col-span-2">
            <label className="block text-xs font-medium text-slate-700">Problem Title</label>
            <input
              type="text"
              required
              minLength={3}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Two Sum Sorted"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">Difficulty</label>
            <select
              value={difficulty}
              onChange={(e) => setDifficulty(e.target.value as ProblemDifficulty)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="EASY">EASY</option>
              <option value="MEDIUM">MEDIUM</option>
              <option value="HARD">HARD</option>
            </select>
          </div>
        </div>

        <div className="grid gap-4 lg:grid-cols-2">
          <div>
            <label className="block text-xs font-medium text-slate-700">
              Statement (Markdown)
            </label>
            <textarea
              required
              minLength={10}
              rows={8}
              value={statementMd}
              onChange={(e) => setStatementMd(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 p-3 font-mono text-xs"
            />
          </div>
          <div>
            <span className="block text-xs font-medium text-slate-700">Live Preview (XSS-Safe)</span>
            <div className="mt-1 h-[196px] overflow-y-auto rounded-lg border border-slate-200 bg-slate-50 p-3">
              <MarkdownPreview content={statementMd} />
            </div>
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <label className="block text-xs font-medium text-slate-700">Input Format</label>
            <textarea
              rows={3}
              value={inputFormatMd}
              onChange={(e) => setInputFormatMd(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 p-2.5 font-mono text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">Output Format</label>
            <textarea
              rows={3}
              value={outputFormatMd}
              onChange={(e) => setOutputFormatMd(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 p-2.5 font-mono text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">Constraints</label>
            <textarea
              rows={3}
              value={constraintsMd}
              onChange={(e) => setConstraintsMd(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 p-2.5 font-mono text-xs"
            />
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label className="block text-xs font-medium text-slate-700">
              Time Limit (ms){limits ? ` ≤ ${limits.max_time_limit_ms}` : ""}
            </label>
            <input
              type="number"
              min={100}
              max={limits?.max_time_limit_ms ?? 30000}
              value={timeLimitMs}
              onChange={(e) => setTimeLimitMs(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">
              Memory (MB){limits ? ` ≤ ${limits.max_memory_limit_mb}` : ""}
            </label>
            <input
              type="number"
              min={32}
              max={limits?.max_memory_limit_mb ?? 4096}
              value={memoryLimitMb}
              onChange={(e) => setMemoryLimitMb(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">Marks</label>
            <input
              type="number"
              min={1}
              value={totalMarks}
              onChange={(e) => setTotalMarks(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">Comparison Mode</label>
            <select
              value={comparisonMode}
              onChange={(e) => setComparisonMode(e.target.value as ComparisonMode)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs"
            >
              <option value="IGNORE_TRAILING_WHITESPACE">Ignore trailing whitespace</option>
              <option value="EXACT">Exact match</option>
              <option value="TOKEN">Token-by-token</option>
              <option value="FLOAT_TOLERANCE">Float tolerance</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">AI Weight (%)</label>
            <input
              type="number"
              min={0}
              max={100}
              value={aiWeightPercent}
              onChange={(e) => setAiWeightPercent(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700">Tags (comma-separated)</label>
          <input
            type="text"
            value={tagsText}
            onChange={(e) => setTagsText(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
          />
        </div>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={submitting}
            className="rounded-lg bg-slate-900 px-5 py-2.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-60"
          >
            {submitting ? "Creating..." : "Create Draft & Continue"}
          </button>
        </div>
      </form>
    </div>
  );
}
