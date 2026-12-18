"use client";

import React, { useEffect, useState } from "react";
import { ApiError, apiFetch } from "@/lib/api";
import type { PlatformSettings } from "@/types/api";

const ALL_LANGUAGES = ["python", "cpp", "c", "java", "javascript"];

export default function AdminSettingsPage() {
  const [settings, setSettings] = useState<PlatformSettings | null>(null);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void apiFetch<PlatformSettings>("/api/admin/settings")
      .then(setSettings)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Failed to load settings."));
  }, []);

  const toggleLanguage = (lang: string) => {
    if (!settings) return;
    const exists = settings.enabled_languages.includes(lang);
    const next = exists
      ? settings.enabled_languages.filter((l) => l !== lang)
      : [...settings.enabled_languages, lang];
    setSettings({ ...settings, enabled_languages: next });
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!settings) return;
    setSaving(true);
    setMessage(null);
    setError(null);
    try {
      const updated = await apiFetch<PlatformSettings>("/api/admin/settings", {
        method: "PATCH",
        body: {
          enabled_languages: settings.enabled_languages,
          max_time_limit_ms: settings.max_time_limit_ms,
          max_memory_limit_mb: settings.max_memory_limit_mb,
          max_runs_per_minute: settings.max_runs_per_minute,
          ai_enabled: settings.ai_enabled,
          smtp_host: settings.smtp_host,
          smtp_port: settings.smtp_port,
          smtp_from_email: settings.smtp_from_email,
          smtp_from_name: settings.smtp_from_name,
          smtp_use_tls: settings.smtp_use_tls,
        },
      });
      setSettings(updated);
      setMessage("Platform settings saved and audited.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update settings.");
    } finally {
      setSaving(false);
    }
  };

  if (!settings) {
    return <div className="text-xs text-slate-500">{error || "Loading settings..."}</div>;
  }

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Platform Settings</h1>
        <p className="text-xs text-slate-500">
          Control allowed languages, execution ceiling limits, AI availability, and SMTP transport.
        </p>
      </div>

      {message && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-800">
          {message}
        </div>
      )}
      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">
          {error}
        </div>
      )}

      <form onSubmit={handleSave} className="space-y-6 rounded-xl border border-slate-200 bg-white p-6">
        <div>
          <h2 className="text-sm font-semibold text-slate-900">Enabled Programming Languages</h2>
          <div className="mt-3 flex flex-wrap gap-2">
            {ALL_LANGUAGES.map((lang) => {
              const checked = settings.enabled_languages.includes(lang);
              return (
                <label
                  key={lang}
                  className={`flex cursor-pointer items-center gap-2 rounded-lg border px-3 py-2 font-mono text-xs ${
                    checked
                      ? "border-slate-900 bg-slate-900 text-white"
                      : "border-slate-200 bg-white text-slate-700"
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleLanguage(lang)}
                    className="sr-only"
                  />
                  {lang}
                </label>
              );
            })}
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <label className="block text-xs font-medium text-slate-700">Max Time Limit (ms)</label>
            <input
              type="number"
              min={500}
              max={30000}
              value={settings.max_time_limit_ms}
              onChange={(e) =>
                setSettings({ ...settings, max_time_limit_ms: Number(e.target.value) })
              }
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">Max Memory Limit (MB)</label>
            <input
              type="number"
              min={64}
              max={4096}
              value={settings.max_memory_limit_mb}
              onChange={(e) =>
                setSettings({ ...settings, max_memory_limit_mb: Number(e.target.value) })
              }
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">Max Runs / Minute</label>
            <input
              type="number"
              min={1}
              max={200}
              value={settings.max_runs_per_minute}
              onChange={(e) =>
                setSettings({ ...settings, max_runs_per_minute: Number(e.target.value) })
              }
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
            />
          </div>
        </div>

        <div className="border-t border-slate-200 pt-5">
          <label className="flex items-center justify-between">
            <div>
              <span className="block text-sm font-semibold text-slate-900">
                AI Judge & Test Case Assistant
              </span>
              <span className="text-xs text-slate-500">
                Global kill-switch for all outbound LLM judging calls.
              </span>
            </div>
            <input
              type="checkbox"
              checked={settings.ai_enabled}
              onChange={(e) => setSettings({ ...settings, ai_enabled: e.target.checked })}
              className="h-4 w-4 accent-slate-900"
            />
          </label>
        </div>

        <div className="space-y-4 border-t border-slate-200 pt-5">
          <h2 className="text-sm font-semibold text-slate-900">SMTP Email Configuration</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-700">SMTP Host</label>
              <input
                type="text"
                value={settings.smtp_host}
                onChange={(e) => setSettings({ ...settings, smtp_host: e.target.value })}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">SMTP Port</label>
              <input
                type="number"
                value={settings.smtp_port}
                onChange={(e) => setSettings({ ...settings, smtp_port: Number(e.target.value) })}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">From Email</label>
              <input
                type="email"
                value={settings.smtp_from_email}
                onChange={(e) => setSettings({ ...settings, smtp_from_email: e.target.value })}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">From Name</label>
              <input
                type="text"
                value={settings.smtp_from_name}
                onChange={(e) => setSettings({ ...settings, smtp_from_name: e.target.value })}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <label className="flex items-center gap-2 text-xs text-slate-700">
            <input
              type="checkbox"
              checked={settings.smtp_use_tls}
              onChange={(e) => setSettings({ ...settings, smtp_use_tls: e.target.checked })}
            />
            Use STARTTLS
          </label>
        </div>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={saving}
            className="rounded-lg bg-slate-900 px-5 py-2.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-60"
          >
            {saving ? "Saving..." : "Save Settings"}
          </button>
        </div>
      </form>
    </div>
  );
}
