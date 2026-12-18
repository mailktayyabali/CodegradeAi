"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiFetch, setCsrfToken } from "@/lib/api";
import type { SessionResponse, User } from "@/types/api";

interface AuthContextValue {
  user: User | null;
  csrfToken: string | null;
  loading: boolean;
  setSession: (session: SessionResponse | null) => void;
  refresh: () => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [csrfToken, setToken] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const setSession = useCallback((session: SessionResponse | null) => {
    if (session) {
      setUser(session.user);
      setToken(session.csrf_token);
      setCsrfToken(session.csrf_token);
    } else {
      setUser(null);
      setToken(null);
      setCsrfToken(null);
    }
  }, []);

  const refresh = useCallback(async () => {
    try {
      const session = await apiFetch<SessionResponse>("/api/auth/me");
      setSession(session);
    } catch {
      setSession(null);
    } finally {
      setLoading(false);
    }
  }, [setSession]);

  const logout = useCallback(async () => {
    try {
      await apiFetch("/api/auth/logout", { method: "POST" });
    } finally {
      setSession(null);
    }
  }, [setSession]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return (
    <AuthContext.Provider value={{ user, csrfToken, loading, setSession, refresh, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
