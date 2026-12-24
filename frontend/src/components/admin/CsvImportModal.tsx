"use client";

import React, { useState } from "react";
import { Modal } from "@/components/Modal";
import { StatusBadge } from "@/components/StatusBadge";
import { ApiError, apiFetch } from "@/lib/api";
import type { CsvImportResponse } from "@/types/api";

interface CsvImportModalProps {
  open: boolean;
  onClose: () => void;
  onImported: () => Promise<void>;
}

export function CsvImportModal({ open, onClose, onImported }: CsvImportModalProps) {
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [csvResult, setCsvResult] = useState<CsvImportResponse | null>(null);
  const [csvError, setCsvError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);

  const handleClose = () => {
    setCsvError(null);
    setCsvResult(null);
    setCsvFile(null);
    onClose();
  };

  const handleImport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!csvFile) return;
    setCsvError(null);
    setCsvResult(null);
    setUploading(true);
    try {
      const formData = new FormData();
      formData.append("file", csvFile);
      const res = await apiFetch<CsvImportResponse>("/api/admin/users/import-csv", {
        method: "POST",
        body: formData,
      });
      setCsvResult(res);
      await onImported();
    } catch (err) {
      setCsvError(err instanceof ApiError ? err.message : "CSV import failed.");
    } finally {
      setUploading(false);
    }
  };

  return (
    <Modal open={open} title="Bulk Import Students from CSV" onClose={handleClose} maxWidth="max-w-2xl">
      <form onSubmit={handleImport} className="space-y-4">
        <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
          Expected header columns: <code className="font-mono">email,full_name</code> (optional{" "}
          <code className="font-mono">password</code> column; if omitted, each student receives an
          email invitation link).
        </div>

        {csvError && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
            {csvError}
          </div>
        )}

        <input
          type="file"
          accept=".csv,text/csv"
          required
          onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
          className="block w-full text-xs text-slate-700 file:mr-3 file:rounded-lg file:border-0 file:bg-slate-900 file:px-3 file:py-2 file:text-xs file:font-medium file:text-white"
        />

        <div className="flex justify-end gap-2">
          <button
            type="button"
            onClick={handleClose}
            className="rounded-lg border border-slate-200 px-4 py-2 text-xs font-medium text-slate-700"
          >
            Close
          </button>
          <button
            type="submit"
            disabled={!csvFile || uploading}
            className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white disabled:opacity-60"
          >
            {uploading ? "Importing..." : "Upload & Import"}
          </button>
        </div>

        {csvResult && (
          <div className="space-y-3 border-t border-slate-200 pt-4">
            <div className="flex gap-3 text-xs">
              <StatusBadge label={`CREATED: ${csvResult.created_count}`} tone="success" />
              <StatusBadge label={`SKIPPED: ${csvResult.skipped_count}`} tone="warning" />
              <StatusBadge label={`ERRORS: ${csvResult.error_count}`} tone="danger" />
            </div>
            <div className="max-h-56 overflow-y-auto rounded-lg border border-slate-200">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 font-semibold text-slate-600">
                  <tr>
                    <th className="px-3 py-2">Row</th>
                    <th className="px-3 py-2">Email</th>
                    <th className="px-3 py-2">Result</th>
                    <th className="px-3 py-2">Detail</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {csvResult.rows.map((r) => (
                    <tr key={`${r.row_number}-${r.email}`}>
                      <td className="px-3 py-1.5 font-mono">{r.row_number}</td>
                      <td className="px-3 py-1.5 font-mono">{r.email}</td>
                      <td className="px-3 py-1.5">
                        <StatusBadge
                          label={r.status}
                          tone={
                            r.status === "CREATED"
                              ? "success"
                              : r.status === "SKIPPED"
                                ? "warning"
                                : "danger"
                          }
                        />
                      </td>
                      <td className="px-3 py-1.5 text-slate-600">{r.detail}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </form>
    </Modal>
  );
}
