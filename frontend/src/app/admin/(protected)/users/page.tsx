"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Plus, Search, Trash2, Upload } from "lucide-react";
import { Modal } from "@/components/Modal";
import { StatusBadge } from "@/components/StatusBadge";
import { ApiError, apiFetch } from "@/lib/api";
import type { CsvImportResponse, PaginatedResponse, User, UserRole } from "@/types/api";

export default function AdminUsersPage() {
  const [users, setUsers] = useState<User[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [roleFilter, setRoleFilter] = useState<string>("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [createOpen, setCreateOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [newEmail, setNewEmail] = useState("");
  const [newRole, setNewRole] = useState<UserRole>("TEACHER");
  const [newPassword, setNewPassword] = useState("");
  const [sendInvite, setSendInvite] = useState(true);
  const [formError, setFormError] = useState<string | null>(null);

  const [csvOpen, setCsvOpen] = useState(false);
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [csvResult, setCsvResult] = useState<CsvImportResponse | null>(null);
  const [csvError, setCsvError] = useState<string | null>(null);
  const [uploadingCsv, setUploadingCsv] = useState(false);

  const loadUsers = useCallback(async () => {
    setLoading(true);
    setError(null);
    const params = new URLSearchParams({ page: String(page), page_size: "20" });
    if (roleFilter) params.set("role", roleFilter);
    if (search.trim()) params.set("search", search.trim());

    try {
      const data = await apiFetch<PaginatedResponse<User>>(`/api/admin/users?${params.toString()}`);
      setUsers(data.items);
      setTotal(data.total);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load users.");
    } finally {
      setLoading(false);
    }
  }, [page, roleFilter, search]);

  useEffect(() => {
    void loadUsers();
  }, [loadUsers]);

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    try {
      await apiFetch<User>("/api/admin/users", {
        method: "POST",
        body: {
          full_name: newName,
          email: newEmail,
          role: newRole,
          password: newPassword.trim() ? newPassword.trim() : null,
          send_invite: sendInvite,
          is_active: true,
        },
      });
      setCreateOpen(false);
      setNewName("");
      setNewEmail("");
      setNewPassword("");
      await loadUsers();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Failed to create user.");
    }
  };

  const toggleActive = async (target: User) => {
    try {
      await apiFetch<User>(`/api/admin/users/${target.id}`, {
        method: "PATCH",
        body: { is_active: !target.is_active },
      });
      await loadUsers();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update user.");
    }
  };

  const handleDelete = async (target: User) => {
    if (!window.confirm(`Delete account for ${target.email}?`)) return;
    try {
      await apiFetch(`/api/admin/users/${target.id}`, { method: "DELETE" });
      await loadUsers();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete user.");
    }
  };

  const handleCsvImport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!csvFile) return;
    setCsvError(null);
    setCsvResult(null);
    setUploadingCsv(true);
    try {
      const formData = new FormData();
      formData.append("file", csvFile);
      const res = await apiFetch<CsvImportResponse>("/api/admin/users/import-csv", {
        method: "POST",
        body: formData,
      });
      setCsvResult(res);
      await loadUsers();
    } catch (err) {
      setCsvError(err instanceof ApiError ? err.message : "CSV import failed.");
    } finally {
      setUploadingCsv(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Users & CSV Onboarding</h1>
          <p className="text-xs text-slate-500">
            Manage Teacher, Student, and Admin accounts ({total} total).
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => {
              setCsvResult(null);
              setCsvError(null);
              setCsvOpen(true);
            }}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            <Upload className="h-3.5 w-3.5" />
            Import Students CSV
          </button>
          <button
            type="button"
            onClick={() => {
              setFormError(null);
              setCreateOpen(true);
            }}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-medium text-white hover:bg-slate-800"
          >
            <Plus className="h-3.5 w-3.5" />
            Add User
          </button>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-3.5">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setPage(1);
              setSearch(e.target.value);
            }}
            placeholder="Search by name or email..."
            className="w-full rounded-lg border border-slate-200 py-1.5 pr-3 pl-9 text-xs text-slate-900 focus:border-slate-900 focus:outline-none"
          />
        </div>
        <select
          value={roleFilter}
          onChange={(e) => {
            setPage(1);
            setRoleFilter(e.target.value);
          }}
          className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-700"
        >
          <option value="">All roles</option>
          <option value="ADMIN">ADMIN</option>
          <option value="TEACHER">TEACHER</option>
          <option value="STUDENT">STUDENT</option>
        </select>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">
          {error}
        </div>
      )}

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-200 bg-slate-50 font-semibold text-slate-600">
            <tr>
              <th className="px-4 py-3">User</th>
              <th className="px-4 py-3">Role</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Verified</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {loading ? (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-center text-slate-500">
                  Loading users...
                </td>
              </tr>
            ) : users.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-center text-slate-500">
                  No users found.
                </td>
              </tr>
            ) : (
              users.map((u) => (
                <tr key={u.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3">
                    <p className="font-medium text-slate-900">{u.full_name}</p>
                    <p className="font-mono text-[11px] text-slate-500">{u.email}</p>
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge
                      label={u.role}
                      tone={u.role === "ADMIN" ? "info" : u.role === "TEACHER" ? "warning" : "neutral"}
                    />
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge
                      label={u.is_active ? "ACTIVE" : "INACTIVE"}
                      tone={u.is_active ? "success" : "danger"}
                    />
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-slate-600">
                    {u.email_verified_at ? "YES" : "PENDING"}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => toggleActive(u)}
                        className="rounded border border-slate-200 px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-100"
                      >
                        {u.is_active ? "Deactivate" : "Activate"}
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDelete(u)}
                        className="rounded border border-rose-200 p-1 text-rose-600 hover:bg-rose-50"
                        title="Delete user"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <Modal open={createOpen} title="Create User Account" onClose={() => setCreateOpen(false)}>
        <form onSubmit={handleCreateUser} className="space-y-4">
          {formError && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
              {formError}
            </div>
          )}
          <div>
            <label className="block text-xs font-medium text-slate-700">Full name</label>
            <input
              type="text"
              required
              minLength={2}
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">Email</label>
            <input
              type="email"
              required
              value={newEmail}
              onChange={(e) => setNewEmail(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">Role</label>
            <select
              value={newRole}
              onChange={(e) => setNewRole(e.target.value as UserRole)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="TEACHER">TEACHER (Judge)</option>
              <option value="STUDENT">STUDENT</option>
              <option value="ADMIN">ADMIN</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">
              Initial password (optional — leave blank to send invitation link)
            </label>
            <input
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              placeholder="Optional initial password"
            />
          </div>
          <label className="flex items-center gap-2 text-xs text-slate-700">
            <input
              type="checkbox"
              checked={sendInvite}
              onChange={(e) => setSendInvite(e.target.checked)}
            />
            Send welcome / invitation email
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setCreateOpen(false)}
              className="rounded-lg border border-slate-200 px-4 py-2 text-xs font-medium text-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white"
            >
              Create Account
            </button>
          </div>
        </form>
      </Modal>

      <Modal
        open={csvOpen}
        title="Bulk Import Students from CSV"
        onClose={() => setCsvOpen(false)}
        maxWidth="max-w-2xl"
      >
        <form onSubmit={handleCsvImport} className="space-y-4">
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
              onClick={() => setCsvOpen(false)}
              className="rounded-lg border border-slate-200 px-4 py-2 text-xs font-medium text-slate-700"
            >
              Close
            </button>
            <button
              type="submit"
              disabled={!csvFile || uploadingCsv}
              className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white disabled:opacity-60"
            >
              {uploadingCsv ? "Importing..." : "Upload & Import"}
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
    </div>
  );
}
