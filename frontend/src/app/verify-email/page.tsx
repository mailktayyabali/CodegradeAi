"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { ApiError, apiFetch } from "@/lib/api";
import type { MessageResponse } from "@/types/api";

function VerifyEmailContent() {
  const searchParams = useSearchParams();
  const token = searchParams.get("token");

  const [status, setStatus] = useState<"idle" | "verifying" | "success" | "error">(
    token ? "verifying" : "idle"
  );
  const [message, setMessage] = useState<string>("");
  const [resendEmail, setResendEmail] = useState("");

  useEffect(() => {
    if (!token) return;
    let cancelled = false;

    const verify = async () => {
      try {
        const resp = await apiFetch<MessageResponse>("/api/auth/verify-email", {
          method: "POST",
          body: { token },
        });
        if (!cancelled) {
          setStatus("success");
          setMessage(resp.message);
        }
      } catch (err) {
        if (!cancelled) {
          setStatus("error");
          setMessage(err instanceof ApiError ? err.message : "Verification failed.");
        }
      }
    };

    void verify();
    return () => {
      cancelled = true;
    };
  }, [token]);

  const handleResend = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const resp = await apiFetch<MessageResponse>("/api/auth/resend-verification", {
        method: "POST",
        body: { email: resendEmail },
      });
      setMessage(resp.message);
      setStatus("success");
    } catch (err) {
      setStatus("error");
      setMessage(err instanceof ApiError ? err.message : "Failed to resend email.");
    }
  };

  return (
    <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-7 shadow-sm">
      <h1 className="text-xl font-bold text-slate-900">Email Verification</h1>

      {status === "verifying" && (
        <p className="mt-3 text-sm text-slate-600">Verifying your token...</p>
      )}

      {status === "success" && (
        <div className="mt-4 space-y-4 rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-xs text-emerald-800">
          <p>{message}</p>
          <Link
            href="/login"
            className="inline-block rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white"
          >
            Continue to Sign in
          </Link>
        </div>
      )}

      {status === "error" && (
        <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 p-3.5 text-xs text-rose-700">
          {message}
        </div>
      )}

      {(status === "idle" || status === "error") && (
        <form onSubmit={handleResend} className="mt-5 space-y-3">
          <p className="text-xs text-slate-600">
            Need a new verification link? Enter your registered email below:
          </p>
          <input
            type="email"
            required
            value={resendEmail}
            onChange={(e) => setResendEmail(e.target.value)}
            placeholder="student@university.edu"
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900"
          />
          <button
            type="submit"
            className="w-full rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
          >
            Resend verification email
          </button>
        </form>
      )}
    </div>
  );
}

export default function VerifyEmailPage() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-12">
      <Suspense
        fallback={
          <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-7 text-sm text-slate-600">
            Loading verification...
          </div>
        }
      >
        <VerifyEmailContent />
      </Suspense>
    </div>
  );
}
