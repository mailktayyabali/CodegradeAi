"use client";

import React, { useEffect } from "react";
import { useRouter } from "next/navigation";
import { BookOpen, ClipboardCheck } from "lucide-react";
import { SidebarShell, type NavItem } from "@/components/SidebarShell";
import { useAuth } from "@/context/AuthContext";

const TEACHER_NAV: NavItem[] = [
  { href: "/teacher", label: "Overview", icon: <BookOpen className="h-4 w-4" /> },
  { href: "/teacher#tests", label: "Timed Tests (Phase 4)", icon: <ClipboardCheck className="h-4 w-4" /> },
];

export default function TeacherDashboardPage() {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (loading) return;
    if (!user) router.replace("/login");
    else if (user.role !== "TEACHER") router.replace("/forbidden");
  }, [loading, user, router]);

  if (loading || !user || user.role !== "TEACHER") {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-500">
        Verifying Teacher session...
      </div>
    );
  }

  return (
    <SidebarShell portalTitle="CodeGrade AI" portalBadge="TEACHER / JUDGE" navItems={TEACHER_NAV}>
      <div className="space-y-6">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Welcome, {user.full_name}</h1>
          <p className="text-xs text-slate-500">
            Teacher / Judge authenticated workspace (Phase 1 RBAC verified).
          </p>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="text-sm font-semibold text-slate-900">Problem Bank & Reference Gate</h2>
            <p className="mt-1 text-xs text-slate-600">
              Scheduled for Phase 3: author Markdown statements, public & hidden test suites, and
              verify reference solutions before publishing.
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="text-sm font-semibold text-slate-900">
              Tests, Submissions & AI Moderation
            </h2>
            <p className="mt-1 text-xs text-slate-600">
              Scheduled for Phases 4–6: timed assessments, live student drafts, AI disagreement
              review, score overrides, and CSV exports.
            </p>
          </div>
        </div>
      </div>
    </SidebarShell>
  );
}
