"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Terminal } from "lucide-react";
import { ApiError, apiFetch } from "@/lib/api";
import type { MessageResponse } from "@/types/api";

export default function RegisterPage() {
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setSubmitting(true);
    try {
      const resp = await apiFetch<MessageResponse>("/api/auth/register", {
        method: "POST",
        body: { full_name: fullName, email, password },
      });
      setSuccess(resp.message);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Registration failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-12">
      <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-7 shadow-sm">
        <Link href="/" className="mb-6 flex items-center gap-2 text-slate-900">
          <Terminal className="h-5 w-5 text-emerald-600" />
          <span className="text-sm font-bold">CodeGrade AI</span>
        </Link>

        <h1 className="text-xl font-bold text-slate-900">Student Registration</h1>
        <p className="mt-1 text-xs text-slate-500">
          You will receive an email verification link before signing in.
        </p>

        {error && (
          <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-700">
            {error}
          </div>
        )}

        {success ? (
          <div className="mt-5 space-y-4 rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-xs text-emerald-800">
            <p className="font-medium">{success}</p>
            <p>
              In local development, inspect your verification email in Mailpit at{" "}
              <span className="font-mono font-semibold">http://localhost:8025</span>.
            </p>
            <Link
              href="/login"
              className="inline-block rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white"
            >
              Go to Sign in
            </Link>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            <div>
              <label htmlFor="fullName" className="block text-xs font-medium text-slate-700">
                Full name
              </label>
              <input
                id="fullName"
                type="text"
                required
                minLength={2}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
                placeholder="Ayesha Khan"
              />
            </div>

            <div>
              <label htmlFor="reg-email" className="block text-xs font-medium text-slate-700">
                Email address
              </label>
              <input
                id="reg-email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
                placeholder="ayesha@university.edu"
              />
            </div>

            <div>
              <label htmlFor="reg-password" className="block text-xs font-medium text-slate-700">
                Password
              </label>
              <input
                id="reg-password"
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
                placeholder="Minimum 8 chars, letters + numbers"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-60"
            >
              {submitting ? "Creating account..." : "Create student account"}
            </button>
          </form>
        )}

        <p className="mt-6 text-center text-xs text-slate-600">
          Already registered?{" "}
          <Link href="/login" className="font-semibold text-slate-900 hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
