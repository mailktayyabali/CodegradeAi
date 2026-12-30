"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { CheckCircle2, Clock, Play, Send } from "lucide-react";
import { CodeEditor } from "@/components/CodeEditor";
import { MarkdownPreview } from "@/components/MarkdownPreview";
import { StatusBadge } from "@/components/StatusBadge";
import { ApiError, apiFetch } from "@/lib/api";
import type {
  IntegrityEventType,
  RunCodeResponse,
  StudentHintResponse,
  StudentProblemInTest,
  StudentSubmission,
  StudentTestDetail,
} from "@/types/api";

function formatRemaining(ms: number): string {
  const totalSec = Math.max(0, Math.floor(ms / 1000));
  const h = Math.floor(totalSec / 3600);
  const m = Math.floor((totalSec % 3600) / 60);
  const s = totalSec % 60;
  return [h, m, s].map((v) => String(v).padStart(2, "0")).join(":");
}

export default function StudentSolvePage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const testId = params.id;

  const [test, setTest] = useState<StudentTestDetail | null>(null);
  const [selectedProblemId, setSelectedProblemId] = useState<string | null>(null);
  const [problemData, setProblemData] = useState<StudentProblemInTest | null>(null);
  const [language, setLanguage] = useState("python");
  const [code, setCode] = useState("");
  const [customInput, setCustomInput] = useState("");
  const [saveState, setSaveState] = useState<"idle" | "saving" | "saved">("idle");
  const [running, setRunning] = useState(false);
  const [runResult, setRunResult] = useState<RunCodeResponse | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [finishing, setFinishing] = useState(false);
  const [hintLoading, setHintLoading] = useState(false);
  const [hint, setHint] = useState<StudentHintResponse | null>(null);
  const [activeSubmission, setActiveSubmission] = useState<StudentSubmission | null>(null);
  const [history, setHistory] = useState<StudentSubmission[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [clockOffsetMs, setClockOffsetMs] = useState(0);
  const [remainingMs, setRemainingMs] = useState<number | null>(null);

  const autosaveTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const pendingDraftRef = useRef<{ problemId: string; language: string; code: string } | null>(
    null
  );
  // Keep latest per-(problem, language) edits locally so switching languages never loses code.
  const localDraftsRef = useRef<Map<string, string>>(new Map());

  const isExpired = remainingMs !== null && remainingMs <= 0;

  const draftKey = (pid: string, lang: string) => `${pid}::${lang}`;

  const flushPendingDraft = useCallback(() => {
    if (autosaveTimer.current) {
      clearTimeout(autosaveTimer.current);
      autosaveTimer.current = null;
    }
    const pending = pendingDraftRef.current;
    if (!pending) return;
    pendingDraftRef.current = null;
    void apiFetch(`/api/student/tests/${testId}/problems/${pending.problemId}/draft`, {
      method: "PUT",
      body: { language: pending.language, source_code: pending.code },
    })
      .then(() => setSaveState("saved"))
      .catch(() => setSaveState("idle"));
  }, [testId]);

  useEffect(() => {
    return () => flushPendingDraft();
  }, [flushPendingDraft]);

  const reportIntegrity = useCallback(
    (eventType: IntegrityEventType, metadata?: Record<string, unknown>) => {
      void apiFetch(`/api/student/tests/${testId}/integrity-events`, {
        method: "POST",
        body: {
          problem_id: selectedProblemId,
          event_type: eventType,
          metadata_json: metadata,
        },
      }).catch(() => undefined);
    },
    [testId, selectedProblemId]
  );

  // Integrity telemetry listeners (disclosed on briefing page before entering).
  useEffect(() => {
    const onVisibility = () => {
      if (document.hidden) reportIntegrity("TAB_HIDDEN");
    };
    const onBlur = () => reportIntegrity("WINDOW_BLUR");
    const onFullscreen = () => {
      if (!document.fullscreenElement) reportIntegrity("FULLSCREEN_EXIT");
    };
    document.addEventListener("visibilitychange", onVisibility);
    window.addEventListener("blur", onBlur);
    document.addEventListener("fullscreenchange", onFullscreen);
    return () => {
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("blur", onBlur);
      document.removeEventListener("fullscreenchange", onFullscreen);
    };
  }, [reportIntegrity]);

  const loadHistory = useCallback(
    async (problemId: string) => {
      try {
        const rows = await apiFetch<StudentSubmission[]>(
          `/api/student/submissions?test_id=${encodeURIComponent(testId)}&problem_id=${encodeURIComponent(problemId)}`
        );
        setHistory(rows);
      } catch {
        // Non-fatal; keep existing history view
      }
    },
    [testId]
  );

  const loadTest = useCallback(async () => {
    try {
      const data = await apiFetch<StudentTestDetail>(`/api/student/tests/${testId}`);
      setClockOffsetMs(new Date(data.server_time).getTime() - Date.now());
      setTest(data);
      if (data.problems.length > 0 && !selectedProblemId) {
        setSelectedProblemId(data.problems[0].problem_id);
      }
      if (data.enrollment.submitted_at) {
        router.replace(`/student/tests/${testId}`);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load test.");
    }
  }, [testId, selectedProblemId, router]);

  useEffect(() => {
    void loadTest();
  }, [loadTest]);

  // Server-authoritative countdown timer
  useEffect(() => {
    if (!test?.enrollment.expires_at) return;
    const deadline = new Date(test.enrollment.expires_at).getTime();
    const tick = () => {
      const serverNow = Date.now() + clockOffsetMs;
      setRemainingMs(Math.max(0, deadline - serverNow));
    };
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [test?.enrollment.expires_at, clockOffsetMs]);

  // Flush draft & redirect to briefing once server deadline expires.
  useEffect(() => {
    if (!isExpired) return;
    flushPendingDraft();
    const id = setTimeout(() => {
      router.replace(`/student/tests/${testId}`);
    }, 2500);
    return () => clearTimeout(id);
  }, [isExpired, flushPendingDraft, router, testId]);

  // Load selected problem + drafts + history
  useEffect(() => {
    if (!selectedProblemId) return;
    let active = true;
    setRunResult(null);
    setHint(null);
    setActiveSubmission(null);
    setHistory([]);
    void (async () => {
      try {
        const data = await apiFetch<StudentProblemInTest>(
          `/api/student/tests/${testId}/problems/${selectedProblemId}`
        );
        if (!active) return;
        setProblemData(data);
        for (const d of data.drafts) {
          const k = draftKey(selectedProblemId, d.language);
          if (!localDraftsRef.current.has(k)) {
            localDraftsRef.current.set(k, d.source_code);
          }
        }
        const defaultLang = data.allowed_languages[0] || "python";
        const pickedLang = data.drafts[0]?.language || defaultLang;
        setLanguage(pickedLang);
        const cached = localDraftsRef.current.get(draftKey(selectedProblemId, pickedLang));
        const starter = data.problem.starter_codes.find((s) => s.language === pickedLang);
        setCode(cached !== undefined ? cached : starter?.code || "");
        void loadHistory(selectedProblemId);
        if (data.in_flight_submission_id) {
          const sub = await apiFetch<StudentSubmission>(
            `/api/student/submissions/${data.in_flight_submission_id}`
          );
          if (active) setActiveSubmission(sub);
        }
      } catch (err) {
        if (active) setError(err instanceof ApiError ? err.message : "Failed to load problem.");
      }
    })();
    return () => {
      active = false;
    };
  }, [testId, selectedProblemId, loadHistory]);

  // Poll in-flight submission status until FINISHED (skip tick while tab is hidden)
  useEffect(() => {
    if (!activeSubmission || activeSubmission.status === "FINISHED") return;
    const id = setInterval(async () => {
      if (typeof document !== "undefined" && document.hidden) return;
      try {
        const updated = await apiFetch<StudentSubmission>(
          `/api/student/submissions/${activeSubmission.id}`
        );
        setActiveSubmission(updated);
        if (updated.status === "FINISHED") {
          void loadTest();
          if (selectedProblemId) void loadHistory(selectedProblemId);
        }
      } catch {
        // Keep polling on transient error
      }
    }, 1500);
    return () => clearInterval(id);
  }, [activeSubmission, loadTest, loadHistory, selectedProblemId]);

  function scheduleAutosave(nextProblemId: string, nextLang: string, nextCode: string) {
    if (isExpired) return;
    localDraftsRef.current.set(draftKey(nextProblemId, nextLang), nextCode);
    pendingDraftRef.current = { problemId: nextProblemId, language: nextLang, code: nextCode };
    setSaveState("saving");
    if (autosaveTimer.current) clearTimeout(autosaveTimer.current);
    autosaveTimer.current = setTimeout(() => {
      flushPendingDraft();
    }, 800);
  }

  function handleSelectProblem(nextProblemId: string) {
    if (nextProblemId === selectedProblemId) return;
    flushPendingDraft();
    setSelectedProblemId(nextProblemId);
  }

  function handleLanguageChange(nextLang: string) {
    flushPendingDraft();
    setLanguage(nextLang);
    if (!problemData || !selectedProblemId) return;
    const cached = localDraftsRef.current.get(draftKey(selectedProblemId, nextLang));
    const starter = problemData.problem.starter_codes.find((s) => s.language === nextLang);
    setCode(cached !== undefined ? cached : starter?.code || "");
  }

  async function handleRun() {
    if (!selectedProblemId || isExpired) return;
    setRunning(true);
    setError(null);
    setRunResult(null);
    try {
      const res = await apiFetch<RunCodeResponse>(
        `/api/student/tests/${testId}/problems/${selectedProblemId}/run`,
        {
          method: "POST",
          body: {
            language,
            source_code: code,
            custom_input: customInput.length > 0 ? customInput : undefined,
          },
        }
      );
      setRunResult(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Run failed.");
    } finally {
      setRunning(false);
    }
  }

  async function handleSubmit() {
    if (!selectedProblemId || isExpired) return;
    flushPendingDraft();
    setSubmitting(true);
    setError(null);
    try {
      const res = await apiFetch<StudentSubmission>(
        `/api/student/tests/${testId}/problems/${selectedProblemId}/submit`,
        {
          method: "POST",
          body: { language, source_code: code },
        }
      );
      setActiveSubmission(res);
      void loadHistory(selectedProblemId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Submission failed.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleFinishTest() {
    const confirmed = window.confirm(
      "Finish and lock this test attempt now? You will not be able to edit or submit afterward."
    );
    if (!confirmed) return;
    flushPendingDraft();
    setFinishing(true);
    setError(null);
    try {
      await apiFetch(`/api/student/tests/${testId}/finish`, { method: "POST" });
      router.replace(`/student/tests/${testId}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not finish test.");
      setFinishing(false);
    }
  }

  return (
    <div className="flex h-[calc(100vh-5rem)] flex-col gap-3">
      {/* Top toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5">
        <div className="flex flex-wrap items-center gap-2">
          {test?.problems.map((p) => (
            <button
              key={p.problem_id}
              type="button"
              onClick={() => handleSelectProblem(p.problem_id)}
              className={`rounded-lg border px-2.5 py-1 text-xs font-medium ${
                selectedProblemId === p.problem_id
                  ? "border-slate-900 bg-slate-900 text-white"
                  : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
              }`}
            >
              {p.display_order + 1}. {p.title}{" "}
              <span className="ml-1 opacity-75">
                {p.progress === "SOLVED" ? "✓" : p.progress === "ATTEMPTED" ? "•" : ""}
              </span>
            </button>
          ))}
        </div>

        <div className="flex items-center gap-3">
          <span className="text-[11px] text-slate-500">
            {saveState === "saving" ? "Saving..." : saveState === "saved" ? "Draft saved" : ""}
          </span>
          {remainingMs !== null && (
            <span
              className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 font-mono text-xs font-semibold ${
                isExpired
                  ? "bg-rose-100 text-rose-800"
                  : remainingMs <= 5 * 60 * 1000
                  ? "bg-amber-100 text-amber-900"
                  : "bg-slate-100 text-slate-900"
              }`}
            >
              <Clock className="h-3.5 w-3.5" />
              {formatRemaining(remainingMs)}
            </span>
          )}
          <button
            type="button"
            onClick={handleFinishTest}
            disabled={finishing || isExpired}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            <CheckCircle2 className="h-3.5 w-3.5" />
            {finishing ? "Finishing..." : "Finish Test"}
          </button>
        </div>
      </div>

      {isExpired && (
        <div className="rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900">
          Time has expired. Your saved drafts are queued for automatic submission. Redirecting...
        </div>
      )}

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {error}
        </div>
      )}

      {/* Split pane */}
      <div className="grid min-h-0 flex-1 gap-3 lg:grid-cols-2">
        {/* Left: problem statement & public examples */}
        <div className="overflow-y-auto rounded-xl border border-slate-200 bg-white p-5">
          {problemData ? (
            <div className="space-y-4">
              <div>
                <h2 className="text-lg font-bold text-slate-900">{problemData.problem.title}</h2>
                <p className="mt-1 font-mono text-[11px] text-slate-500">
                  Time: {problemData.problem.time_limit_ms}ms · Memory:{" "}
                  {problemData.problem.memory_limit_mb}MB · Submissions:{" "}
                  {history.length || problemData.submission_count}/
                  {problemData.max_submissions_per_problem}
                </p>
              </div>
              <MarkdownPreview content={problemData.problem.statement_md} />
              {problemData.problem.input_format_md && (
                <div>
                  <h3 className="text-xs font-semibold uppercase text-slate-500">Input Format</h3>
                  <MarkdownPreview content={problemData.problem.input_format_md} />
                </div>
              )}
              {problemData.problem.output_format_md && (
                <div>
                  <h3 className="text-xs font-semibold uppercase text-slate-500">Output Format</h3>
                  <MarkdownPreview content={problemData.problem.output_format_md} />
                </div>
              )}
              {problemData.problem.constraints_md && (
                <div>
                  <h3 className="text-xs font-semibold uppercase text-slate-500">Constraints</h3>
                  <MarkdownPreview content={problemData.problem.constraints_md} />
                </div>
              )}
              <div className="space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-xs font-semibold uppercase text-slate-500">AI Conceptual Hint</h3>
                  <button
                    type="button"
                    disabled={hintLoading || isExpired || !selectedProblemId}
                    onClick={async () => {
                      if (!selectedProblemId) return;
                      setHintLoading(true);
                      setError(null);
                      try {
                        const res = await apiFetch<StudentHintResponse>(
                          `/api/student/tests/${testId}/problems/${selectedProblemId}/hint`,
                          { method: "POST", body: { language, source_code: code } }
                        );
                        setHint(res);
                      } catch (err) {
                        setError(err instanceof ApiError ? err.message : "Could not load hint.");
                      } finally {
                        setHintLoading(false);
                      }
                    }}
                    className="rounded border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-100 disabled:opacity-50"
                  >
                    {hintLoading ? "Thinking..." : "Get Logged Hint"}
                  </button>
                </div>
                {hint && (
                  <div className="rounded-lg border border-indigo-200 bg-indigo-50/50 p-2.5 text-xs text-indigo-950">
                    <p>{hint.hint_text}</p>
                    <p className="mt-1 font-mono text-[10px] text-indigo-700">
                      Hints used: {hint.hints_used}/{hint.max_hints} (logged for teacher review)
                    </p>
                  </div>
                )}
              </div>
              <div className="space-y-2">
                <h3 className="text-xs font-semibold uppercase text-slate-500">Public Examples</h3>
                {problemData.problem.public_test_cases.map((tc, i) => (
                  <div key={tc.id} className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
                    <div className="font-semibold text-slate-700">Example {i + 1}</div>
                    <pre className="mt-1 font-mono text-[11px] text-slate-800">
                      {"Input:\n"}
                      {tc.input_text}
                    </pre>
                    <pre className="mt-1 font-mono text-[11px] text-slate-800">
                      {"Output:\n"}
                      {tc.expected_output_text}
                    </pre>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <p className="text-xs text-slate-500">Select a problem to begin.</p>
          )}
        </div>

        {/* Right: Monaco editor + Run/Submit console */}
        <div className="flex min-h-0 flex-col gap-2">
          <div className="flex items-center justify-between gap-2">
            <select
              value={language}
              disabled={isExpired}
              onChange={(e) => handleLanguageChange(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 font-mono text-xs disabled:opacity-50"
            >
              {(problemData?.allowed_languages || ["python"]).map((lang) => (
                <option key={lang} value={lang}>
                  {lang}
                </option>
              ))}
            </select>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={handleRun}
                disabled={running || !problemData || isExpired}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-50 disabled:opacity-50"
              >
                <Play className="h-3.5 w-3.5" />
                {running ? "Running..." : "Run"}
              </button>
              <button
                type="button"
                onClick={handleSubmit}
                disabled={
                  submitting ||
                  !problemData ||
                  isExpired ||
                  (activeSubmission !== null && activeSubmission.status !== "FINISHED")
                }
                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                <Send className="h-3.5 w-3.5" />
                {submitting ? "Submitting..." : "Submit"}
              </button>
            </div>
          </div>

          <div className="min-h-[260px] flex-1">
            <CodeEditor
              language={language}
              value={code}
              readOnly={isExpired}
              onChange={(next) => {
                setCode(next);
                if (selectedProblemId) {
                  scheduleAutosave(selectedProblemId, language, next);
                }
              }}
              onPasteLength={(length) => reportIntegrity("PASTE", { length })}
            />
          </div>

          <div className="max-h-60 overflow-y-auto rounded-xl border border-slate-200 bg-white p-3 text-xs">
            <div className="mb-2">
              <label className="block text-[11px] font-semibold uppercase text-slate-500">
                Custom Stdin (optional)
              </label>
              <textarea
                rows={2}
                disabled={isExpired}
                value={customInput}
                onChange={(e) => setCustomInput(e.target.value)}
                className="mt-1 w-full rounded border border-slate-200 p-1.5 font-mono text-[11px] disabled:opacity-50"
              />
            </div>

            {activeSubmission && (
              <div className="mb-2 rounded-lg border border-slate-200 bg-slate-50 p-2.5">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-800">Latest Submission</span>
                  <StatusBadge
                    label={activeSubmission.verdict || activeSubmission.status}
                    tone={
                      activeSubmission.verdict === "AC"
                        ? "success"
                        : activeSubmission.status !== "FINISHED"
                        ? "warning"
                        : "danger"
                    }
                  />
                </div>
                <p className="mt-1 font-mono text-[11px] text-slate-600">
                  Passed: {activeSubmission.passed_count}/{activeSubmission.total_count} ·{" "}
                  {activeSubmission.peak_time_ms}ms · {activeSubmission.peak_memory_kb}KB
                </p>
                {activeSubmission.verdict === "IE" && (
                  <p className="mt-1 text-[11px] text-amber-800">
                    The execution runner hit a temporary internal error (not your code). Please try
                    submitting again shortly.
                  </p>
                )}
                {activeSubmission.compile_output && (
                  <pre className="mt-1 whitespace-pre-wrap rounded bg-slate-900 p-2 font-mono text-[10px] text-rose-200">
                    {activeSubmission.compile_output}
                  </pre>
                )}
                {activeSubmission.case_results.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {activeSubmission.case_results.map((cr) => (
                      <span
                        key={cr.ordinal}
                        className="rounded border border-slate-200 bg-white px-2 py-0.5 font-mono text-[10px]"
                      >
                        {cr.is_public ? "Pub" : "Hid"} #{cr.ordinal + 1}: {cr.verdict}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            )}

            {runResult && (
              <div className="mb-2 space-y-2">
                {runResult.compile_output && (
                  <pre className="whitespace-pre-wrap rounded bg-slate-900 p-2 font-mono text-[11px] text-rose-200">
                    {runResult.compile_output}
                  </pre>
                )}
                {runResult.results.map((r) => (
                  <div key={r.label} className="rounded border border-slate-200 p-2">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold">{r.label}</span>
                      <StatusBadge
                        label={r.verdict}
                        tone={r.verdict === "AC" ? "success" : "danger"}
                      />
                    </div>
                    <pre className="mt-1 font-mono text-[10px] text-slate-700">
                      {"Out: "}
                      {r.actual_output}
                    </pre>
                    {r.expected_output !== null && (
                      <pre className="font-mono text-[10px] text-slate-500">
                        {"Exp: "}
                        {r.expected_output}
                      </pre>
                    )}
                    {r.stderr && (
                      <pre className="font-mono text-[10px] text-rose-700">
                        {"Err: "}
                        {r.stderr}
                      </pre>
                    )}
                  </div>
                ))}
              </div>
            )}

            {history.length > 0 && (
              <div className="border-t border-slate-100 pt-2">
                <h4 className="mb-1.5 text-[11px] font-semibold uppercase text-slate-500">
                  Submission History ({history.length})
                </h4>
                <div className="space-y-1">
                  {history.map((sub) => (
                    <button
                      key={sub.id}
                      type="button"
                      onClick={() => setActiveSubmission(sub)}
                      className="flex w-full items-center justify-between rounded border border-slate-100 px-2 py-1 text-left font-mono text-[10px] hover:bg-slate-50"
                    >
                      <span>
                        {sub.language} · {sub.passed_count}/{sub.total_count} ·{" "}
                        {new Date(sub.created_at).toLocaleTimeString()}
                      </span>
                      <StatusBadge
                        label={sub.verdict || sub.status}
                        tone={
                          sub.verdict === "AC"
                            ? "success"
                            : sub.status !== "FINISHED"
                            ? "warning"
                            : "danger"
                        }
                      />
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
