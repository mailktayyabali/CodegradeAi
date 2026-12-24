"use client";

import React, { useState } from "react";
import { Modal } from "@/components/Modal";
import { ApiError, apiFetch } from "@/lib/api";
import type { User, UserRole } from "@/types/api";

interface CreateUserModalProps {
  open: boolean;
  onClose: () => void;
  onCreated: () => Promise<void>;
}

export function CreateUserModal({ open, onClose, onCreated }: CreateUserModalProps) {
  const [newName, setNewName] = useState("");
  const [newEmail, setNewEmail] = useState("");
  const [newRole, setNewRole] = useState<UserRole>("TEACHER");
  const [newPassword, setNewPassword] = useState("");
  const [sendInvite, setSendInvite] = useState(true);
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleClose = () => {
    setFormError(null);
    onClose();
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    setSubmitting(true);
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
      setNewName("");
      setNewEmail("");
      setNewPassword("");
      await onCreated();
      onClose();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Failed to create user.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal open={open} title="Create User Account" onClose={handleClose}>
      <form onSubmit={handleSubmit} className="space-y-4">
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
            onClick={handleClose}
            className="rounded-lg border border-slate-200 px-4 py-2 text-xs font-medium text-slate-700"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={submitting}
            className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white disabled:opacity-60"
          >
            {submitting ? "Creating..." : "Create Account"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
