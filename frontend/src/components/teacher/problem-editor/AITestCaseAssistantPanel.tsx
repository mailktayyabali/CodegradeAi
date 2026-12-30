"use client";

import React, { useState } from "react";
import { Sparkles } from "lucide-react";
import { StatusBadge } from "@/components/StatusBadge";
import { ApiError, apiFetch } from "@/lib/api";
import type { AITestCaseGenerateResponse, VerifiedTestCaseCandidate } from "@/types/api";

interface Props {
  problemId: string;
  onApproved: () => Promise<void>;
  onBanner: (banner: { tone: "success" | "error"; text: string }) => void;
}

interface SelectableCandidate extends VerifiedTestCaseCandidate {
  selected: boolean;
  isPublic: boolean;
}

export function AITestCaseAssistantPanel({ problemId, onApproved, onBanner }: Props) {
  const [count, setCount] = useState(4);
  const [focus, setFocus] = useState("");
  const [generating, setGenerating] = useState(false);
  const [approving, setApproving] = useState(false);
  const [candidates, setCandidates] = useState<SelectableCandidate[]>([]);
  const [discardedReasons, setDiscardedReasons] = useState<string[]>([]);
  const [meta, setMeta] = useState<string>("");

  const handleGenerate = async () => {
    setGenerating(true);
    setDiscardedReasons([]);
    try {
      const res = await apiFetch<AITestCaseGenerateResponse>(
        `/api/problems/${problemId}/ai-testcases/generate`,
        {
          method: "POST",
          body: { count, focus },
        },
      );
      setCandidates(
        res.candidates.map((c) => ({
          ...c,
          selected: true,
          isPublic: c.suggested_visibility === "PUBLIC",
        })),
      );
      setDiscardedReasons(res.discarded_reasons);
      setMeta(`${res.model_name} · ${res.prompt_version}`);
    } catch (err) {
      onBanner({
        tone: "error",
        text: err instanceof ApiError ? err.message : "Failed to generate AI test cases.",
      });
    } finally {
      setGenerating(false);
    }
  };

  const handleApprove = async () => {
    const picked = candidates.filter((c) => c.selected);
    if (picked.length === 0) return;
    setApproving(true);
    try {
      await apiFetch(`/api/problems/${problemId}/ai-testcases/approve`, {
        method: "POST",
        body: {
          cases: picked.map((c) => ({
            input_text: c.stdin_input,
            expected_output_text: c.expected_output,
            is_public: c.isPublic,
            weight: 1.0,
            explanation: `[AI ${c.category}] ${c.rationale}`.slice(0, 300),
          })),
        },
      });
      setCandidates([]);
      onBanner({
        tone: "success",
        text: `Approved ${picked.length} AI test case(s). Re-verify the reference solution before publishing.`,
      });
      await onApproved();
    } catch (err) {
      onBanner({
        tone: "error",
        text: err instanceof ApiError ? err.message : "Failed to approve AI test cases.",
      });
    } finally {
      setApproving(false);
    }
  };

  return (
    <div className="space-y-3 rounded-xl border border-indigo-200 bg-indigo-50/40 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="flex items-center gap-1.5 text-xs font-semibold text-indigo-950">
            <Sparkles className="h-3.5 w-3.5 text-indigo-600" />
            AI Test Case Assistant
          </h3>
          <p className="text-[11px] text-indigo-800/80">
            AI proposes inputs only; expected outputs are computed strictly by running your
            reference solution in the sandbox.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <input
            type="number"
            min={1}
            max={12}
            value={count}
            onChange={(e) => setCount(Math.max(1, Math.min(12, Number(e.target.value) || 1)))}
            className="w-16 rounded-lg border border-indigo-200 bg-white px-2 py-1 text-xs"
            aria-label="Number of AI test cases"
          />
          <input
            type="text"
            value={focus}
            onChange={(e) => setFocus(e.target.value)}
            placeholder="Optional focus (e.g. overflow, empty)"
            className="w-52 rounded-lg border border-indigo-200 bg-white px-2.5 py-1 text-xs"
          />
          <button
            type="button"
            onClick={handleGenerate}
            disabled={generating}
            className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {generating ? "Generating..." : "Suggest Edge Cases"}
          </button>
        </div>
      </div>

      {discardedReasons.length > 0 && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-2 text-[11px] text-amber-800">
          {discardedReasons.map((r) => (
            <div key={r}>{r}</div>
          ))}
        </div>
      )}

      {candidates.length > 0 && (
        <div className="space-y-2">
          <div className="flex items-center justify-between text-[11px] text-slate-600">
            <span className="font-mono">{meta}</span>
            <button
              type="button"
              onClick={handleApprove}
              disabled={approving || candidates.every((c) => !c.selected)}
              className="rounded-lg bg-emerald-600 px-3 py-1 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
            >
              {approving
                ? "Saving..."
                : `Approve Selected (${candidates.filter((c) => c.selected).length})`}
            </button>
          </div>

          <div className="grid gap-2 md:grid-cols-2">
            {candidates.map((c, idx) => (
              <div
                key={`${c.category}-${idx}`}
                className="space-y-2 rounded-lg border border-slate-200 bg-white p-3 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <label className="flex items-center gap-2 font-semibold text-slate-800">
                    <input
                      type="checkbox"
                      checked={c.selected}
                      onChange={(e) =>
                        setCandidates((prev) =>
                          prev.map((item, i) =>
                            i === idx ? { ...item, selected: e.target.checked } : item,
                          ),
                        )
                      }
                    />
                    <StatusBadge label={c.category} tone="info" />
                  </label>
                  <button
                    type="button"
                    onClick={() =>
                      setCandidates((prev) =>
                        prev.map((item, i) =>
                          i === idx ? { ...item, isPublic: !item.isPublic } : item,
                        ),
                      )
                    }
                    className="rounded border border-slate-200 px-2 py-0.5 text-[11px] font-medium text-slate-700 hover:bg-slate-100"
                  >
                    {c.isPublic ? "PUBLIC" : "HIDDEN"}
                  </button>
                </div>
                <p className="text-[11px] text-slate-600">{c.rationale}</p>
                <div className="grid grid-cols-2 gap-2 font-mono text-[11px]">
                  <pre className="max-h-20 overflow-auto rounded bg-slate-50 p-1.5 text-slate-800">
                    {"stdin:\n"}
                    {c.stdin_input}
                  </pre>
                  <pre className="max-h-20 overflow-auto rounded bg-emerald-50 p-1.5 text-emerald-900">
                    {"expected:\n"}
                    {c.expected_output}
                  </pre>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
