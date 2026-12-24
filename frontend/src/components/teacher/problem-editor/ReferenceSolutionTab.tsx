"use client";

import React, { useState } from "react";
import { CheckCircle2, Play } from "lucide-react";
import { StatusBadge } from "@/components/StatusBadge";
import { ApiError, apiFetch } from "@/lib/api";
import type { StaffProblemDetail, VerificationReport } from "@/types/api";

interface ReferenceSolutionTabProps {
  problem: StaffProblemDetail;
  enabledLangs: string[];
  onUpdated: (next: StaffProblemDetail) => void;
  onReload: () => Promise<void>;
  onBanner: (banner: { tone: "success" | "error"; text: string } | null) => void;
}

export function ReferenceSolutionTab({
  problem,
  enabledLangs,
  onUpdated,
  onReload,
  onBanner,
}: ReferenceSolutionTabProps) {
  const [refLang, setRefLang] = useState(
    problem.reference_solution?.language || enabledLangs[0] || "python"
  );
  const [refCode, setRefCode] = useState(problem.reference_solution?.source_code || "");
  const [report, setReport] = useState<VerificationReport | null>(
    problem.reference_solution?.verification_report_json ?? null
  );
  const [busy, setBusy] = useState(false);

  const handleSave = async () => {
    onBanner(null);
    setBusy(true);
    try {
      await apiFetch(`/api/problems/${problem.id}/reference-solution`, {
        method: "PUT",
        body: { language: refLang, source_code: refCode },
      });
      setReport(null);
      await onReload();
      onBanner({ tone: "success", text: "Reference solution saved. Run verification next." });
    } catch (err) {
      onBanner({ tone: "error", text: err instanceof ApiError ? err.message : "Save failed." });
    } finally {
      setBusy(false);
    }
  };

  const handleVerify = async () => {
    onBanner(null);
    setBusy(true);
    try {
      const rep = await apiFetch<VerificationReport>(`/api/problems/${problem.id}/verify-reference`, {
        method: "POST",
      });
      setReport(rep);
      await onReload();
      onBanner({
        tone: rep.passed ? "success" : "error",
        text: rep.passed
          ? `Reference solution passed all ${rep.total_count} test cases!`
          : `Verification failed: ${rep.overall_verdict} (${rep.passed_count}/${rep.total_count} passed).`,
      });
    } catch (err) {
      onBanner({
        tone: "error",
        text: err instanceof ApiError ? err.message : "Verification error.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleVerifyAndPublish = async () => {
    onBanner(null);
    setBusy(true);
    try {
      const updated = await apiFetch<StaffProblemDetail>(
        `/api/problems/${problem.id}/verify-and-publish`,
        { method: "POST" }
      );
      setReport(updated.reference_solution?.verification_report_json ?? null);
      onUpdated(updated);
      onBanner({ tone: "success", text: "Reference verified and problem PUBLISHED!" });
    } catch (err) {
      if (err instanceof ApiError) {
        const detail = (err.detail as { detail?: { report?: VerificationReport } } | null)?.detail;
        if (detail?.report) {
          setReport(detail.report);
        }
        onBanner({ tone: "error", text: err.message });
      } else {
        onBanner({ tone: "error", text: "Publish failed." });
      }
      await onReload();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5 rounded-xl border border-slate-200 bg-white p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-slate-900">
            Reference Solution & Pre-Publish Gate
          </h2>
          <p className="text-xs text-slate-500">
            Before publishing, your reference solution must pass 100% of public and hidden test
            cases within limits.
          </p>
        </div>
        <select
          value={refLang}
          onChange={(e) => setRefLang(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-1.5 font-mono text-xs"
        >
          {enabledLangs.map((lang) => (
            <option key={lang} value={lang}>
              {lang}
            </option>
          ))}
        </select>
      </div>

      <textarea
        rows={14}
        value={refCode}
        onChange={(e) => setRefCode(e.target.value)}
        placeholder="Paste authoritative reference solution..."
        className="w-full rounded-lg border border-slate-300 p-3 font-mono text-xs"
      />

      <div className="flex flex-wrap items-center justify-end gap-2">
        <button
          type="button"
          onClick={handleSave}
          disabled={busy || !refCode.trim()}
          className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-60"
        >
          Save Reference Code
        </button>
        <button
          type="button"
          onClick={handleVerify}
          disabled={busy || !problem.reference_solution}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-900 bg-white px-4 py-2 text-xs font-medium text-slate-900 hover:bg-slate-100 disabled:opacity-60"
        >
          <Play className="h-3.5 w-3.5" />
          Run Verification
        </button>
        <button
          type="button"
          onClick={handleVerifyAndPublish}
          disabled={busy || !problem.reference_solution}
          className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-700 px-4 py-2 text-xs font-medium text-white hover:bg-emerald-800 disabled:opacity-60"
        >
          <CheckCircle2 className="h-3.5 w-3.5" />
          Verify & Publish
        </button>
      </div>

      {report && (
        <div className="space-y-3 border-t border-slate-200 pt-4">
          <div className="flex flex-wrap items-center gap-3">
            <StatusBadge
              label={`${report.overall_verdict} (${report.passed_count}/${report.total_count})`}
              tone={report.passed ? "success" : "danger"}
            />
            <span className="font-mono text-xs text-slate-600">
              Peak: {report.peak_time_ms}ms / {report.peak_memory_kb}KB
            </span>
          </div>
          {report.compile_output && (
            <pre className="overflow-x-auto rounded-lg bg-slate-900 p-3 font-mono text-xs text-rose-200">
              {report.compile_output}
            </pre>
          )}
          {report.cases.length > 0 && (
            <div className="overflow-x-auto rounded-lg border border-slate-200">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 font-semibold text-slate-600">
                  <tr>
                    <th className="px-3 py-2">#</th>
                    <th className="px-3 py-2">Type</th>
                    <th className="px-3 py-2">Verdict</th>
                    <th className="px-3 py-2">Time / Mem</th>
                    <th className="px-3 py-2">Detail</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {report.cases.map((c) => (
                    <tr key={c.case_id}>
                      <td className="px-3 py-1.5 font-mono">{c.ordinal}</td>
                      <td className="px-3 py-1.5 font-mono">{c.is_public ? "PUBLIC" : "HIDDEN"}</td>
                      <td className="px-3 py-1.5">
                        <StatusBadge
                          label={c.verdict}
                          tone={c.verdict === "AC" ? "success" : "danger"}
                        />
                      </td>
                      <td className="px-3 py-1.5 font-mono text-[11px]">
                        {c.time_ms}ms / {c.memory_kb}KB
                      </td>
                      <td className="max-w-xs truncate px-3 py-1.5 font-mono text-[11px] text-slate-600">
                        {c.verdict === "AC"
                          ? "Matched"
                          : c.stderr || `got=${JSON.stringify(c.actual_preview)}`}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
