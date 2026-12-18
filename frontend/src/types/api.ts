export type UserRole = "ADMIN" | "TEACHER" | "STUDENT";

export type EmailStatus = "QUEUED" | "SENT" | "FAILED";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  email_verified_at: string | null;
  locked_until: string | null;
  created_at: string;
}

export interface SessionResponse {
  user: User;
  csrf_token: string;
}

export interface MessageResponse {
  message: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface PlatformSettings {
  enabled_languages: string[];
  max_time_limit_ms: number;
  max_memory_limit_mb: number;
  max_runs_per_minute: number;
  ai_enabled: boolean;
  smtp_host: string;
  smtp_port: number;
  smtp_from_email: string;
  smtp_from_name: string;
  smtp_use_tls: boolean;
  updated_at: string;
}

export interface AuditLog {
  id: string;
  actor_id: string | null;
  actor_email: string | null;
  actor_role: string | null;
  action: string;
  target_type: string | null;
  target_id: string | null;
  metadata_json: Record<string, unknown> | null;
  ip_address: string | null;
  created_at: string;
}

export interface EmailLog {
  id: string;
  recipient_email: string;
  template_type: string;
  subject: string;
  status: EmailStatus;
  attempt_count: number;
  max_attempts: number;
  last_error: string | null;
  created_at: string;
  sent_at: string | null;
}

export interface CsvImportRowResult {
  row_number: number;
  email: string;
  status: "CREATED" | "SKIPPED" | "ERROR" | string;
  detail: string;
}

export interface CsvImportResponse {
  created_count: number;
  skipped_count: number;
  error_count: number;
  rows: CsvImportRowResult[];
}

export interface SystemStatusResponse {
  health: {
    status: string;
    components: Record<
      string,
      {
        status: string;
        detail?: string;
        details?: Record<string, unknown>;
      }
    >;
  };
  active_workers: string[];
  users_by_role: Record<string, number>;
  email_counts: Record<string, number>;
  judging_queue: {
    queued: number;
    running: number;
    failed: number;
  };
}
