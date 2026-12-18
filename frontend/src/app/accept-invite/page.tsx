"use client";

import React, { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { ApiError, apiFetch } from "@/lib/api";
import type { MessageResponse } from "@/types/api";

function AcceptInviteForm() {
  const searchParams = useSearchParams();
  const token = searchParams.get("token") || "";

  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setMessage(null);
    setSubmitting(true);
    try {
      const resp = await apiFetch<MessageResponse>("/api/auth/accept-invite", {
        method: "POST",
        body: {
          token,
          full_name: fullName.trim() ? fullName.trim() : undefined,
          password,
        },
      });
      setMessage(resp.message);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to activate account.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-7 shadow-sm">
      <h1 className="text-xl font-bold text-slate-900">Accept Account Invitation</h1>
      <p className="mt-1 text-xs text-slate-500">
        Set your password to activate your CodeGrade AI account.
      </p>

      {!token && (
        <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-800">
          Missing invitation token. Open the link from your invitation email.
        </div>
      )}
      {error && (
        <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 p-3.5 text-xs text-rose-700">
          {error}
        </div>
      )}
      {message ? (
        <div className="mt-4 space-y-4 rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-xs text-emerald-800">
          <p>{message}</p>
          <Link
            href="/login"
            className="inline-block rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white"
          >
            Sign in
          </Link>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div>
            <label htmlFor="invite-name" className="block text-xs font-medium text-slate-700">
              Full name (optional override)
            </label>
            <input
              id="invite-name"
              type="text"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900"
              placeholder="Leave blank to keep invited name"
            />
          </div>
          <div>
            <label htmlFor="invite-pw" className="block text-xs font-medium text-slate-700">
              Password
            </label>
            <input
              id="invite-pw"
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900"
              placeholder="Minimum 8 chars, letters + numbers"
            />
          </div>
          <button
            type="submit"
            disabled={!token || submitting}
            className="w-full rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-60"
          >
            {submitting ? "Activating..." : "Activate account"}
          </button>
        </form>
      )}
    </div>
  );
}

export default function AcceptInvitePage() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-12">
      <Suspense
        fallback={
          <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-7 text-sm text-slate-600">
            Loading invitation...
          </div>
        }
      >
        <AcceptInviteForm />
      </Suspense>
    </div>
  );
}
