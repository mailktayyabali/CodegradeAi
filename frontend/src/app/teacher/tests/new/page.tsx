"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { ApiError, apiFetch } from "@/lib/api";
import type { PaginatedResponse, ProblemSummary, TestDetail } from "@/types/api";

function toLocalInputValue(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(
    date.getHours()
  )}:${pad(date.getMinutes())}`;
}

export default function NewTestPage() {
  const router = useRouter();
  const [problems, setProblems] = useState<ProblemSummary[]>([]);
  const [enabledLangs, setEnabledLangs] = useState<string[]>(["python", "cpp", "java", "javascript"]);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [opensAt, setOpensAt] = useState(() => toLocalInputValue(new Date()));
  const [closesAt, setClosesAt] = useState(() =>
    toLocalInputValue(new Date(Date.now() + 24 * 60 * 60 * 1000))
  );
  const [durationMinutes, setDurationMinutes] = useState(60);
  const [maxSubs, setMaxSubs] = useState(20);
  const [accessPassword, setAccessPassword] = useState("");
  const [selectedLangs, setSelectedLangs] = useState<string[]>(["python"]);
  const [selectedProblemIds, setSelectedProblemIds] = useState<string[]>([]);
  const [scoringMode, setScoringMode] = useState<"PARTIAL" | "ALL_OR_NOTHING">("PARTIAL");
  const [aggregationMode, setAggregationMode] = useState<"BEST" | "LAST">("BEST");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void (async () => {
      try {
        const [probData, meta] = await Promise.all([
          apiFetch<PaginatedResponse<ProblemSummary>>(
            "/api/problems?status=PUBLISHED&page_size=100"
          ),
          apiFetch<{ enabled_languages: string[] }>("/api/problems/meta/limits"),
        ]);
        setProblems(probData.items);
        if (meta.enabled_languages.length > 0) {
          setEnabledLangs(meta.enabled_languages);
          setSelectedLangs(meta.enabled_languages);
        }
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Failed to load published problems.");
      }
    })();
  }, []);

  function toggleLang(lang: string) {
    setSelectedLangs((prev) =>
      prev.includes(lang) ? prev.filter((l) => l !== lang) : [...prev, lang]
    );
  }

  function toggleProblem(id: string) {
    setSelectedProblemIds((prev) =>
      prev.includes(id) ? prev.filter((p) => p !== id) : [...prev, id]
    );
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (selectedProblemIds.length === 0) {
      setError("Select at least one PUBLISHED problem.");
      return;
    }
    if (selectedLangs.length === 0) {
      setError("Select at least one allowed programming language.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const created = await apiFetch<TestDetail>("/api/tests", {
        method: "POST",
        body: {
          title: title.trim(),
          description,
          opens_at: new Date(opensAt).toISOString(),
          closes_at: new Date(closesAt).toISOString(),
          duration_minutes: durationMinutes,
          allowed_languages: selectedLangs,
          max_submissions_per_problem: maxSubs,
          scoring_mode: scoringMode,
          aggregation_mode: aggregationMode,
          access_password: accessPassword || undefined,
          problems: selectedProblemIds.map((problem_id, display_order) => ({
            problem_id,
            display_order,
          })),
        },
      });
      router.push(`/teacher/tests/${created.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create test.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Create Timed Test</h1>
        <p className="text-xs text-slate-500">
          Select published problems from the bank and configure the server-enforced exam window.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-5 rounded-xl border border-slate-200 bg-white p-6">
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <label className="block text-xs font-medium text-slate-700">Title</label>
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
          </div>
          <div className="sm:col-span-2">
            <label className="block text-xs font-medium text-slate-700">Description / Rules</label>
            <textarea
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">Opens At</label>
            <input
              type="datetime-local"
              required
              value={opensAt}
              onChange={(e) => setOpensAt(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">Closes At</label>
            <input
              type="datetime-local"
              required
              value={closesAt}
              onChange={(e) => setClosesAt(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">Duration (minutes)</label>
            <input
              type="number"
              min={5}
              max={720}
              value={durationMinutes}
              onChange={(e) => setDurationMinutes(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">Max Submissions / Problem</label>
            <input
              type="number"
              min={1}
              max={200}
              value={maxSubs}
              onChange={(e) => setMaxSubs(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">Scoring Mode</label>
            <select
              value={scoringMode}
              onChange={(e) => setScoringMode(e.target.value as "PARTIAL" | "ALL_OR_NOTHING")}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            >
              <option value="PARTIAL">Partial Credit</option>
              <option value="ALL_OR_NOTHING">All or Nothing</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">Submission Aggregation</label>
            <select
              value={aggregationMode}
              onChange={(e) => setAggregationMode(e.target.value as "BEST" | "LAST")}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            >
              <option value="BEST">Best Submission</option>
              <option value="LAST">Last Submission</option>
            </select>
          </div>
          <div className="sm:col-span-2">
            <label className="block text-xs font-medium text-slate-700">
              Optional Access Password (min 4 chars)
            </label>
            <input
              type="password"
              value={accessPassword}
              onChange={(e) => setAccessPassword(e.target.value)}
              placeholder="Leave blank to allow access code only"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
          </div>
        </div>

        <div>
          <span className="block text-xs font-medium text-slate-700">Allowed Languages</span>
          <div className="mt-2 flex flex-wrap gap-2">
            {enabledLangs.map((lang) => (
              <label
                key={lang}
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 font-mono text-xs"
              >
                <input
                  type="checkbox"
                  checked={selectedLangs.includes(lang)}
                  onChange={() => toggleLang(lang)}
                />
                {lang}
              </label>
            ))}
          </div>
        </div>

        <div>
          <span className="block text-xs font-medium text-slate-700">
            Published Problems ({selectedProblemIds.length} selected)
          </span>
          {problems.length === 0 ? (
            <p className="mt-2 text-xs text-amber-700">
              No PUBLISHED problems available yet. Publish a problem first.
            </p>
          ) : (
            <div className="mt-2 max-h-60 space-y-1.5 overflow-y-auto rounded-lg border border-slate-200 p-3">
              {problems.map((p) => (
                <label key={p.id} className="flex cursor-pointer items-center justify-between text-xs">
                  <span className="inline-flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={selectedProblemIds.includes(p.id)}
                      onChange={() => toggleProblem(p.id)}
                    />
                    <span className="font-medium text-slate-900">{p.title}</span>
                  </span>
                  <span className="font-mono text-[11px] text-slate-500">
                    {p.difficulty} · {p.total_marks} pts
                  </span>
                </label>
              ))}
            </div>
          )}
        </div>

        <button
          type="submit"
          disabled={saving}
          className="rounded-lg bg-slate-900 px-5 py-2.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
        >
          {saving ? "Creating..." : "Create Timed Test"}
        </button>
      </form>
    </div>
  );
}
