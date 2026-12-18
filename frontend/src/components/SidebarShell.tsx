"use client";

import React from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { LogOut, Terminal } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { StatusBadge } from "@/components/StatusBadge";

export interface NavItem {
  href: string;
  label: string;
  icon: React.ReactNode;
}

export function SidebarShell({
  portalTitle,
  portalBadge,
  darkHeader = false,
  navItems,
  children,
}: {
  portalTitle: string;
  portalBadge: string;
  darkHeader?: boolean;
  navItems: NavItem[];
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, logout } = useAuth();

  const handleLogout = async () => {
    await logout();
    router.push(user?.role === "ADMIN" ? "/admin/login" : "/login");
  };

  return (
    <div className="flex min-h-screen flex-col bg-slate-50 lg:flex-row">
      <aside className="w-full border-b border-slate-200 bg-white lg:w-64 lg:shrink-0 lg:border-r lg:border-b-0">
        <div
          className={`flex items-center justify-between border-b px-4 py-4 ${
            darkHeader ? "border-slate-800 bg-slate-900 text-white" : "border-slate-200 bg-white text-slate-900"
          }`}
        >
          <div className="flex items-center gap-2.5">
            <Terminal className="h-5 w-5 text-emerald-500" />
            <div>
              <p className="text-sm font-semibold tracking-tight">{portalTitle}</p>
              <p className="font-mono text-[11px] opacity-75">{portalBadge}</p>
            </div>
          </div>
        </div>

        <nav className="flex flex-wrap gap-1 p-3 lg:flex-col">
          {navItems.map((item) => {
            const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                  active
                    ? "bg-slate-900 text-white"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                }`}
              >
                {item.icon}
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        {user && (
          <div className="border-t border-slate-200 p-4 lg:mt-auto">
            <div className="mb-3 space-y-1">
              <p className="truncate text-sm font-medium text-slate-900">{user.full_name}</p>
              <p className="truncate font-mono text-xs text-slate-500">{user.email}</p>
              <StatusBadge label={user.role} tone="info" />
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="flex w-full items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              <LogOut className="h-3.5 w-3.5" />
              Sign out
            </button>
          </div>
        )}
      </aside>

      <main className="min-w-0 flex-1 p-4 sm:p-6 lg:p-8">{children}</main>
    </div>
  );
}
