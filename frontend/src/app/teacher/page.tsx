"use client";

import React from "react";
import Link from "next/link";
import { ArrowRight, ClipboardList, FileCode2, PlusCircle } from "lucide-react";
import { useAuth } from "@/context/AuthContext";

export default function TeacherDashboardPage() {
  const { user } = useAuth();

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Welcome, {user?.full_name}</h1>
        <p className="text-xs text-slate-500">
          Author coding problems, manage public & hidden test suites, and verify reference
          solutions before publishing.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5">
          <div>
            <FileCode2 className="mb-3 h-5 w-5 text-emerald-600" />
            <h2 className="text-sm font-semibold text-slate-900">Reusable Problem Bank</h2>
            <p className="mt-1 text-xs text-slate-600">
              Browse draft, published, and archived problems; upload ZIP/JSON/CSV test suites; and
              run reference solution verification gates.
            </p>
          </div>
          <Link
            href="/teacher/problems"
            className="mt-4 inline-flex items-center gap-1.5 text-xs font-semibold text-slate-900 hover:underline"
          >
            Open Problem Bank <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        <div className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5">
          <div>
            <PlusCircle className="mb-3 h-5 w-5 text-sky-600" />
            <h2 className="text-sm font-semibold text-slate-900">Author a New Problem</h2>
            <p className="mt-1 text-xs text-slate-600">
              Create a Markdown problem statement with per-language starter templates, weighted test
              cases, and automated verification.
            </p>
          </div>
          <Link
            href="/teacher/problems/new"
            className="mt-4 inline-flex items-center gap-1.5 text-xs font-semibold text-slate-900 hover:underline"
          >
            Create Draft Problem <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        <div className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5">
          <div>
            <ClipboardList className="mb-3 h-5 w-5 text-indigo-600" />
            <h2 className="text-sm font-semibold text-slate-900">Timed Tests & Live Drafts</h2>
            <p className="mt-1 text-xs text-slate-600">
              Schedule assessments from published problems, assign students, share access codes, and
              inspect live drafts & integrity telemetry.
            </p>
          </div>
          <Link
            href="/teacher/tests"
            className="mt-4 inline-flex items-center gap-1.5 text-xs font-semibold text-slate-900 hover:underline"
          >
            Manage Timed Tests <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>
    </div>
  );
}
