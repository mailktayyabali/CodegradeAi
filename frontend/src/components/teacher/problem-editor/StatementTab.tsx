"use client";

import React, { useState } from "react";
import { MarkdownPreview } from "@/components/MarkdownPreview";
import { ApiError, apiFetch } from "@/lib/api";
import type {
  AuthoringLimits,
  ComparisonMode,
  ProblemDifficulty,
  StaffProblemDetail,
} from "@/types/api";

interface StatementTabProps {
  problem: StaffProblemDetail;
  limits: AuthoringLimits | null;
  onUpdated: (next: StaffProblemDetail) => void;
  onBanner: (banner: { tone: "success" | "error"; text: string } | null) => void;
}

export function StatementTab({ problem, limits, onUpdated, onBanner }: StatementTabProps) {
  const [title, setTitle] = useState(problem.title);
  const [statementMd, setStatementMd] = useState(problem.statement_md);
  const [inputFormatMd, setInputFormatMd] = useState(problem.input_format_md);
  const [outputFormatMd, setOutputFormatMd] = useState(problem.output_format_md);
  const [constraintsMd, setConstraintsMd] = useState(problem.constraints_md);
  const [difficulty, setDifficulty] = useState<ProblemDifficulty>(problem.difficulty);
  const [tagsText, setTagsText] = useState(problem.tags.join(", "));
  const [timeLimitMs, setTimeLimitMs] = useState(problem.time_limit_ms);
  const [memoryLimitMb, setMemoryLimitMb] = useState(problem.memory_limit_mb);
  const [totalMarks, setTotalMarks] = useState(problem.total_marks);
  const [comparisonMode, setComparisonMode] = useState<ComparisonMode>(problem.comparison_mode);
  const [floatTolerance, setFloatTolerance] = useState(problem.float_tolerance);
  const [countPublic, setCountPublic] = useState(problem.count_public_in_score);
  const [stopOnFirstFail, setStopOnFirstFail] = useState(problem.stop_on_first_fail);
  const [aiWeightPercent, setAiWeightPercent] = useState(problem.ai_weight_percent);
  const [markingNotes, setMarkingNotes] = useState(problem.judge_marking_notes);
  const [saving, setSaving] = useState(false);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    onBanner(null);
    setSaving(true);
    try {
      const updated = await apiFetch<StaffProblemDetail>(`/api/problems/${problem.id}`, {
        method: "PATCH",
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
          float_tolerance: floatTolerance,
          count_public_in_score: countPublic,
          stop_on_first_fail: stopOnFirstFail,
          ai_weight_percent: aiWeightPercent,
          judge_marking_notes: markingNotes,
        },
      });
      onUpdated(updated);
      onBanner({ tone: "success", text: "Problem details saved." });
    } catch (err) {
      onBanner({ tone: "error", text: err instanceof ApiError ? err.message : "Save failed." });
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={handleSave} className="space-y-5 rounded-xl border border-slate-200 bg-white p-6">
      <div className="grid gap-4 sm:grid-cols-3">
        <div className="sm:col-span-2">
          <label className="block text-xs font-medium text-slate-700">Title</label>
          <input
            type="text"
            required
            value={title}
            onChange={(e) => setTitle(e.target.value)}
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
          <label className="block text-xs font-medium text-slate-700">Statement (Markdown)</label>
          <textarea
            rows={9}
            value={statementMd}
            onChange={(e) => setStatementMd(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 p-3 font-mono text-xs"
          />
        </div>
        <div>
          <span className="block text-xs font-medium text-slate-700">Live Preview</span>
          <div className="mt-1 h-[218px] overflow-y-auto rounded-lg border border-slate-200 bg-slate-50 p-3">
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

      <div className="grid gap-4 sm:grid-cols-3 lg:grid-cols-5">
        <div>
          <label className="block text-xs font-medium text-slate-700">
            Time (ms){limits ? ` ≤ ${limits.max_time_limit_ms}` : ""}
          </label>
          <input
            type="number"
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
            value={memoryLimitMb}
            onChange={(e) => setMemoryLimitMb(Number(e.target.value))}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-700">Marks</label>
          <input
            type="number"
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

      {comparisonMode === "FLOAT_TOLERANCE" && (
        <div className="max-w-xs">
          <label className="block text-xs font-medium text-slate-700">Float Tolerance</label>
          <input
            type="number"
            step="any"
            value={floatTolerance}
            onChange={(e) => setFloatTolerance(Number(e.target.value))}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
          />
        </div>
      )}

      <div className="flex flex-wrap gap-6 text-xs text-slate-700">
        <label className="flex items-center gap-2">
          <input
            type="checkbox"
            checked={countPublic}
            onChange={(e) => setCountPublic(e.target.checked)}
          />
          Public test cases count toward score
        </label>
        <label className="flex items-center gap-2">
          <input
            type="checkbox"
            checked={stopOnFirstFail}
            onChange={(e) => setStopOnFirstFail(e.target.checked)}
          />
          Stop judging on first failed test case
        </label>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label className="block text-xs font-medium text-slate-700">Tags</label>
          <input
            type="text"
            value={tagsText}
            onChange={(e) => setTagsText(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-700">
            Judge Marking Notes (Staff & AI Judge only — never shown to students)
          </label>
          <input
            type="text"
            value={markingNotes}
            onChange={(e) => setMarkingNotes(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
          />
        </div>
      </div>

      <div className="flex justify-end">
        <button
          type="submit"
          disabled={saving}
          className="rounded-lg bg-slate-900 px-5 py-2 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-60"
        >
          {saving ? "Saving..." : "Save Details"}
        </button>
      </div>
    </form>
  );
}
