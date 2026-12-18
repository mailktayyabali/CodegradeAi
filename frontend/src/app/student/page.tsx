"use client";

import React, { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Code2, Trophy } from "lucide-react";
import { SidebarShell, type NavItem } from "@/components/SidebarShell";
import { useAuth } from "@/context/AuthContext";

const STUDENT_NAV: NavItem[] = [
  { href: "/student", label: "My Tests", icon: <Code2 className="h-4 w-4" /> },
  { href: "/student#results", label: "Results (Phase 6)", icon: <Trophy className="h-4 w-4" /> },
];

export default function StudentDashboardPage() {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (loading) return;
    if (!user) router.replace("/login");
    else if (user.role !== "STUDENT") router.replace("/forbidden");
  }, [loading, user, router]);

  if (loading || !user || user.role !== "STUDENT") {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-500">
        Verifying Student session...
      </div>
    );
  }

  return (
    <SidebarShell portalTitle="CodeGrade AI" portalBadge="STUDENT PORTAL" navItems={STUDENT_NAV}>
      <div className="space-y-6">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Welcome, {user.full_name}</h1>
          <p className="text-xs text-slate-500">
            Student authenticated workspace (Phase 1 RBAC & email verification active).
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-6">
          <h2 className="text-sm font-semibold text-slate-900">Assigned & Open Coding Tests</h2>
          <p className="mt-1 text-xs text-slate-600">
            In Phase 4, assigned tests, access-code enrollment, and the split-pane Monaco Solve IDE
            will appear here.
          </p>
        </div>
      </div>
    </SidebarShell>
  );
}
