"use client";

import React, { useEffect, useState } from "react";
import { ApiError, apiFetch } from "@/lib/api";
import type { StaffProblemDetail } from "@/types/api";

interface StarterCodeTabProps {
  problem: StaffProblemDetail;
  enabledLangs: string[];
  onReload: () => Promise<void>;
  onBanner: (banner: { tone: "success" | "error"; text: string } | null) => void;
}

export function StarterCodeTab({
  problem,
  enabledLangs,
  onReload,
  onBanner,
}: StarterCodeTabProps) {
  const [starterLang, setStarterLang] = useState(enabledLangs[0] || "python");
  const [starterCodeText, setStarterCodeText] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!enabledLangs.includes(starterLang) && enabledLangs.length > 0) {
      setStarterLang(enabledLangs[0]);
    }
  }, [enabledLangs, starterLang]);

  useEffect(() => {
    const match = problem.starter_codes.find((s) => s.language === starterLang);
    setStarterCodeText(match ? match.code : "");
  }, [problem, starterLang]);

  const handleSave = async () => {
    onBanner(null);
    setBusy(true);
    try {
      await apiFetch(`/api/problems/${problem.id}/starter-codes`, {
        method: "PUT",
        body: { language: starterLang, code: starterCodeText },
      });
      await onReload();
      onBanner({ tone: "success", text: `Saved starter code for ${starterLang}.` });
    } catch (err) {
      onBanner({ tone: "error", text: err instanceof ApiError ? err.message : "Save failed." });
    } finally {
      setBusy(false);
    }
  };

  const hasSaved = problem.starter_codes.some((s) => s.language === starterLang);

  const handleDelete = async () => {
    if (!hasSaved || !window.confirm(`Remove ${starterLang} starter code?`)) return;
    onBanner(null);
    setBusy(true);
    try {
      await apiFetch(`/api/problems/${problem.id}/starter-codes/${starterLang}`, {
        method: "DELETE",
      });
      await onReload();
      onBanner({ tone: "success", text: `Removed starter code for ${starterLang}.` });
    } catch (err) {
      onBanner({ tone: "error", text: err instanceof ApiError ? err.message : "Delete failed." });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-6">
      <div className="flex flex-wrap gap-2">
        {enabledLangs.map((lang) => (
          <button
            key={lang}
            type="button"
            onClick={() => setStarterLang(lang)}
            className={`rounded-lg border px-3 py-1.5 font-mono text-xs ${
              starterLang === lang
                ? "border-slate-900 bg-slate-900 text-white"
                : "border-slate-200 text-slate-700 hover:bg-slate-50"
            }`}
          >
            {lang}
          </button>
        ))}
      </div>
      <textarea
        rows={14}
        value={starterCodeText}
        onChange={(e) => setStarterCodeText(e.target.value)}
        placeholder={`Write ${starterLang} starter code shown to students...`}
        className="w-full rounded-lg border border-slate-300 p-3 font-mono text-xs"
      />
      <div className="flex justify-end gap-2">
        {hasSaved && (
          <button
            type="button"
            onClick={handleDelete}
            disabled={busy}
            className="rounded-lg border border-rose-200 px-4 py-2 text-xs font-medium text-rose-700 hover:bg-rose-50 disabled:opacity-60"
          >
            Remove
          </button>
        )}
        <button
          type="button"
          onClick={handleSave}
          disabled={busy}
          className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-60"
        >
          Save {starterLang} Starter Code
        </button>
      </div>
    </div>
  );
}
