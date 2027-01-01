"use client";

import React, { useState } from "react";
import { Plus, Trash2, Upload } from "lucide-react";
import { Modal } from "@/components/Modal";
import { StatusBadge } from "@/components/StatusBadge";
import { AITestCaseAssistantPanel } from "@/components/teacher/problem-editor/AITestCaseAssistantPanel";
import { ApiError, apiFetch } from "@/lib/api";
import type {
  BulkTestCaseImportResponse,
  StaffProblemDetail,
  StaffTestCase,
} from "@/types/api";

interface TestCasesTabProps {
  problem: StaffProblemDetail;
  onReload: () => Promise<void>;
  onBanner: (banner: { tone: "success" | "error"; text: string } | null) => void;
}

export function TestCasesTab({ problem, onReload, onBanner }: TestCasesTabProps) {
  const [caseModalOpen, setCaseModalOpen] = useState(false);
  const [editingCase, setEditingCase] = useState<StaffTestCase | null>(null);
  const [tcPublic, setTcPublic] = useState(false);
  const [tcWeight, setTcWeight] = useState(1);
  const [tcInput, setTcInput] = useState("");
  const [tcOutput, setTcOutput] = useState("");
  const [tcExplanation, setTcExplanation] = useState("");

  const [bulkOpen, setBulkOpen] = useState(false);
  const [bulkFile, setBulkFile] = useState<File | null>(null);
  const [uploadingBulk, setUploadingBulk] = useState(false);

  const openCaseModal = (tc: StaffTestCase | null) => {
    setEditingCase(tc);
    setTcPublic(tc ? tc.is_public : false);
    setTcWeight(tc ? tc.weight : 1);
    setTcInput(tc ? tc.input_text : "");
    setTcOutput(tc ? tc.expected_output_text : "");
    setTcExplanation(tc ? tc.explanation : "");
    setCaseModalOpen(true);
  };

  const handleSaveCase = async (e: React.FormEvent) => {
    e.preventDefault();
    onBanner(null);
    const body = {
      is_public: tcPublic,
      weight: tcWeight,
      input_text: tcInput,
      expected_output_text: tcOutput,
      explanation: tcExplanation,
    };
    try {
      const path = editingCase
        ? `/api/problems/${problem.id}/test-cases/${editingCase.id}`
        : `/api/problems/${problem.id}/test-cases`;
      await apiFetch(path, { method: editingCase ? "PATCH" : "POST", body });
      setCaseModalOpen(false);
      await onReload();
      onBanner({ tone: "success", text: "Test case saved (re-verify reference before publish)." });
    } catch (err) {
      onBanner({ tone: "error", text: err instanceof ApiError ? err.message : "Failed." });
    }
  };

  const handleDeleteCase = async (tc: StaffTestCase) => {
    if (!window.confirm(`Delete test case #${tc.ordinal}?`)) return;
    try {
      await apiFetch(`/api/problems/${problem.id}/test-cases/${tc.id}`, { method: "DELETE" });
      await onReload();
    } catch (err) {
      onBanner({ tone: "error", text: err instanceof ApiError ? err.message : "Delete failed." });
    }
  };

  const handleBulkUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!bulkFile) return;
    setUploadingBulk(true);
    onBanner(null);
    try {
      const form = new FormData();
      form.append("file", bulkFile);
      const res = await apiFetch<BulkTestCaseImportResponse>(
        `/api/problems/${problem.id}/test-cases/bulk`,
        { method: "POST", body: form }
      );
      setBulkOpen(false);
      setBulkFile(null);
      await onReload();
      onBanner({
        tone: "success",
        text: `Imported ${res.imported_count} test cases (${res.public_count} public, ${res.hidden_count} hidden).`,
      });
    } catch (err) {
      onBanner({
        tone: "error",
        text: err instanceof ApiError ? err.message : "Bulk upload failed.",
      });
    } finally {
      setUploadingBulk(false);
    }
  };

  return (
    <div className="space-y-4">
      <AITestCaseAssistantPanel
        problemId={problem.id}
        onApproved={onReload}
        onBanner={onBanner}
      />
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex gap-2">
          <StatusBadge
            label={`PUBLIC: ${problem.public_case_count} / min 2`}
            tone={problem.public_case_count >= 2 ? "success" : "warning"}
          />
          <StatusBadge
            label={`HIDDEN: ${problem.hidden_case_count} / min 8`}
            tone={problem.hidden_case_count >= 8 ? "success" : "warning"}
          />
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => setBulkOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            <Upload className="h-3.5 w-3.5" />
            Bulk Upload (ZIP / JSON / CSV)
          </button>
          <button
            type="button"
            onClick={() => openCaseModal(null)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
          >
            <Plus className="h-3.5 w-3.5" />
            Add Test Case
          </button>
        </div>
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-200 bg-slate-50 font-semibold text-slate-600">
            <tr>
              <th className="px-4 py-2.5">#</th>
              <th className="px-4 py-2.5">Visibility</th>
              <th className="px-4 py-2.5">Weight</th>
              <th className="px-4 py-2.5">Input (Preview)</th>
              <th className="px-4 py-2.5">Expected Output (Preview)</th>
              <th className="px-4 py-2.5 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {problem.test_cases.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                  No test cases added yet.
                </td>
              </tr>
            ) : (
              problem.test_cases.map((tc) => (
                <tr key={tc.id} className="hover:bg-slate-50">
                  <td className="px-4 py-2.5 font-mono">{tc.ordinal}</td>
                  <td className="px-4 py-2.5">
                    <StatusBadge
                      label={tc.is_public ? "PUBLIC" : "HIDDEN"}
                      tone={tc.is_public ? "info" : "neutral"}
                    />
                  </td>
                  <td className="px-4 py-2.5 font-mono">{tc.weight}</td>
                  <td className="max-w-[240px] truncate px-4 py-2.5 font-mono text-[11px] text-slate-700">
                    {tc.input_text}
                  </td>
                  <td className="max-w-[240px] truncate px-4 py-2.5 font-mono text-[11px] text-slate-700">
                    {tc.expected_output_text}
                  </td>
                  <td className="px-4 py-2.5 text-right">
                    <div className="inline-flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => openCaseModal(tc)}
                        className="rounded border border-slate-200 px-2 py-1 text-[11px] text-slate-700 hover:bg-slate-100"
                      >
                        Edit
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDeleteCase(tc)}
                        className="rounded border border-rose-200 p-1 text-rose-600 hover:bg-rose-50"
                      >
                        <Trash2 className="h-3 w-3" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <Modal
        open={caseModalOpen}
        title={editingCase ? `Edit Test Case #${editingCase.ordinal}` : "Add Test Case"}
        onClose={() => setCaseModalOpen(false)}
        maxWidth="max-w-xl"
      >
        <form onSubmit={handleSaveCase} className="space-y-4">
          <div className="flex items-center justify-between gap-4">
            <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
              <input
                type="checkbox"
                checked={tcPublic}
                onChange={(e) => setTcPublic(e.target.checked)}
              />
              Public example (visible to students)
            </label>
            <div className="flex items-center gap-2">
              <label className="text-xs font-medium text-slate-700">Weight</label>
              <input
                type="number"
                step="0.5"
                min={0.1}
                value={tcWeight}
                onChange={(e) => setTcWeight(Number(e.target.value))}
                className="w-20 rounded-lg border border-slate-300 px-2 py-1 font-mono text-xs"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">Standard Input</label>
            <textarea
              rows={4}
              value={tcInput}
              onChange={(e) => setTcInput(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 p-2.5 font-mono text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">Expected Output</label>
            <textarea
              rows={4}
              value={tcOutput}
              onChange={(e) => setTcOutput(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 p-2.5 font-mono text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">
              Explanation (optional, shown for public examples)
            </label>
            <input
              type="text"
              value={tcExplanation}
              onChange={(e) => setTcExplanation(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setCaseModalOpen(false)}
              className="rounded-lg border border-slate-200 px-4 py-2 text-xs font-medium text-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white"
            >
              Save Test Case
            </button>
          </div>
        </form>
      </Modal>

      <Modal open={bulkOpen} title="Bulk Upload Test Cases" onClose={() => setBulkOpen(false)}>
        <form onSubmit={handleBulkUpload} className="space-y-4">
          <div className="space-y-1 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
            <p className="font-semibold">Supported formats (max 5 MB, 100 cases):</p>
            <p>
              • <code className="font-mono">.json</code>: array of{" "}
              <code className="font-mono">{`{"input","expected_output","is_public","weight"}`}</code>
            </p>
            <p>
              • <code className="font-mono">.csv</code>: headers{" "}
              <code className="font-mono">input,expected_output,is_public,weight</code>
            </p>
            <p>
              • <code className="font-mono">.zip</code>: paired{" "}
              <code className="font-mono">public/01.in + 01.out</code> or{" "}
              <code className="font-mono">in/1.txt + out/1.txt</code>
            </p>
          </div>
          <input
            type="file"
            accept=".zip,.json,.csv"
            required
            onChange={(e) => setBulkFile(e.target.files?.[0] || null)}
            className="block w-full text-xs text-slate-700 file:mr-3 file:rounded-lg file:border-0 file:bg-slate-900 file:px-3 file:py-2 file:text-xs file:font-medium file:text-white"
          />
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setBulkOpen(false)}
              className="rounded-lg border border-slate-200 px-4 py-2 text-xs font-medium text-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={!bulkFile || uploadingBulk}
              className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white disabled:opacity-60"
            >
              {uploadingBulk ? "Uploading..." : "Import Cases"}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
