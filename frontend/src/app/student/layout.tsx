"use client";

import React, { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Code2 } from "lucide-react";
import { SidebarShell, type NavItem } from "@/components/SidebarShell";
import { useAuth } from "@/context/AuthContext";

const STUDENT_NAV: NavItem[] = [
  { href: "/student", label: "My Tests", icon: <Code2 className="h-4 w-4" /> },
];

export default function StudentLayout({ children }: { children: React.ReactNode }) {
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
      {children}
    </SidebarShell>
  );
}
