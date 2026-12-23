"use client";

import React, { useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Code2, ShieldCheck, Terminal } from "lucide-react";
import { useAuth } from "@/context/AuthContext";

export default function HomePage() {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (loading || !user) return;
    if (user.role === "ADMIN") router.replace("/admin/dashboard");
    else if (user.role === "TEACHER") router.replace("/teacher");
    else router.replace("/student");
  }, [loading, user, router]);

  return (
    <div className="flex min-h-screen flex-col bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-2.5">
            <Terminal className="h-6 w-6 text-emerald-600" />
            <span className="text-base font-bold tracking-tight text-slate-900">CodeGrade AI</span>
          </div>
          <div className="flex items-center gap-3">
            <Link
              href="/admin/login"
              className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              Admin Portal
            </Link>
            <Link
              href="/login"
              className="rounded-lg bg-slate-900 px-4 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
            >
              Sign in
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col justify-center px-6 py-16">
        <div className="max-w-2xl space-y-5">
          <div className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-3 py-1 font-mono text-xs text-slate-600">
            <span className="h-2 w-2 rounded-full bg-emerald-500" />
            Self-Hosted Containerized Judge + AI Assessment
          </div>
          <h1 className="text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl">
            Deterministic sandboxing meets AI code review.
          </h1>
          <p className="text-base leading-relaxed text-slate-600">
            Teachers publish verified coding problems with isolated hidden test suites. Students
            solve timed assessments in the browser while a dual-judge engine pairs container
            execution with semantic code evaluation under full teacher control.
          </p>

          <div className="flex flex-wrap gap-3 pt-2">
            <Link
              href="/login"
              className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-5 py-2.5 text-sm font-medium text-white hover:bg-slate-800"
            >
              Student & Teacher Login
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href="/register"
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-5 py-2.5 text-sm font-medium text-slate-800 hover:bg-slate-100"
            >
              Create Student Account
            </Link>
          </div>
        </div>

        <div className="mt-14 grid gap-4 sm:grid-cols-3">
          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <Code2 className="mb-3 h-5 w-5 text-emerald-600" />
            <h2 className="text-sm font-semibold text-slate-900">Isolated Execution</h2>
            <p className="mt-1 text-xs leading-relaxed text-slate-600">
              Ephemeral containers with strict CPU, memory, PID, and read-only filesystem isolation.
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <ShieldCheck className="mb-3 h-5 w-5 text-sky-600" />
            <h2 className="text-sm font-semibold text-slate-900">Zero Hidden-Test Leaks</h2>
            <p className="mt-1 text-xs leading-relaxed text-slate-600">
              Hidden inputs and expected outputs stay server-side—never placed inside sandboxes or
              sent to LLMs.
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <Terminal className="mb-3 h-5 w-5 text-slate-800" />
            <h2 className="text-sm font-semibold text-slate-900">Dedicated Admin Portal</h2>
            <p className="mt-1 text-xs leading-relaxed text-slate-600">
              Separate administrative authentication, CSV bulk student onboarding, audit trails, and
              system health monitoring.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}
