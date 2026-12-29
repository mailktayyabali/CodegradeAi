"use client";

import React, { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Activity, BookOpen, ClipboardList, FileText, Mail, Settings, Users } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { SidebarShell, type NavItem } from "@/components/SidebarShell";

const ADMIN_NAV: NavItem[] = [
  { href: "/admin/dashboard", label: "System Monitor", icon: <Activity className="h-4 w-4" /> },
  { href: "/admin/users", label: "Users & CSV Import", icon: <Users className="h-4 w-4" /> },
  { href: "/admin/problems", label: "Problems Overview", icon: <BookOpen className="h-4 w-4" /> },
  { href: "/admin/tests", label: "Tests Overview", icon: <ClipboardList className="h-4 w-4" /> },
  { href: "/admin/settings", label: "Platform Settings", icon: <Settings className="h-4 w-4" /> },
  { href: "/admin/audit-logs", label: "Audit Logs", icon: <FileText className="h-4 w-4" /> },
  { href: "/admin/email-logs", label: "Email Logs", icon: <Mail className="h-4 w-4" /> },
];

export default function AdminProtectedLayout({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (loading) return;
    if (!user) {
      router.replace("/admin/login");
    } else if (user.role !== "ADMIN") {
      router.replace("/forbidden");
    }
  }, [loading, user, router]);

  if (loading || !user || user.role !== "ADMIN") {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-500">
        Checking administrator session...
      </div>
    );
  }

  return (
    <SidebarShell
      portalTitle="CodeGrade AI"
      portalBadge="ADMIN CONSOLE"
      darkHeader
      navItems={ADMIN_NAV}
    >
      {children}
    </SidebarShell>
  );
}
