"use client";

import React, { useEffect } from "react";
import { useRouter } from "next/navigation";
import { BookOpen, ClipboardList, FileCode2, PlusCircle } from "lucide-react";
import { SidebarShell, type NavItem } from "@/components/SidebarShell";
import { useAuth } from "@/context/AuthContext";

const TEACHER_NAV: NavItem[] = [
  { href: "/teacher", label: "Overview", icon: <BookOpen className="h-4 w-4" /> },
  { href: "/teacher/problems", label: "Problem Bank", icon: <FileCode2 className="h-4 w-4" /> },
  { href: "/teacher/problems/new", label: "New Problem", icon: <PlusCircle className="h-4 w-4" /> },
  { href: "/teacher/tests", label: "Timed Tests", icon: <ClipboardList className="h-4 w-4" /> },
];

export default function TeacherLayout({ children }: { children: React.ReactNode }) {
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
      {children}
    </SidebarShell>
  );
}
