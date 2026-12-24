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

export type ProblemDifficulty = "EASY" | "MEDIUM" | "HARD";
export type ProblemStatus = "DRAFT" | "PUBLISHED" | "ARCHIVED";
export type ComparisonMode =
  | "IGNORE_TRAILING_WHITESPACE"
  | "EXACT"
  | "TOKEN"
  | "FLOAT_TOLERANCE";

export interface AuthoringLimits {
  enabled_languages: string[];
  max_time_limit_ms: number;
  max_memory_limit_mb: number;
}

export interface StarterCode {
  id: string;
  language: string;
  code: string;
}

export interface StaffTestCase {
  id: string;
  ordinal: number;
  is_public: boolean;
  weight: number;
  input_text: string;
  expected_output_text: string;
  explanation: string;
  created_at: string;
}

export interface VerificationCaseResult {
  case_id: string;
  ordinal: number;
  is_public: boolean;
  verdict: string;
  time_ms: number;
  memory_kb: number;
  actual_preview: string;
  expected_preview: string;
  stderr: string;
}

export interface VerificationReport {
  passed: boolean;
  overall_verdict: string;
  passed_count: number;
  total_count: number;
  peak_time_ms: number;
  peak_memory_kb: number;
  compile_output: string;
  verified_at: string | null;
  cases: VerificationCaseResult[];
}

export interface ReferenceSolution {
  id: string;
  language: string;
  source_code: string;
  last_verified_verdict: string | null;
  verification_report_json: VerificationReport | null;
  verified_at: string | null;
  updated_at: string;
}

export interface ProblemSummary {
  id: string;
  title: string;
  slug: string;
  difficulty: ProblemDifficulty;
  tags: string[];
  time_limit_ms: number;
  memory_limit_mb: number;
  total_marks: number;
  comparison_mode: ComparisonMode;
  status: ProblemStatus;
  public_case_count: number;
  hidden_case_count: number;
  is_reference_verified: boolean;
  created_at: string;
  updated_at: string;
}

export interface StaffProblemDetail {
  id: string;
  author_id: string | null;
  title: string;
  slug: string;
  statement_md: string;
  input_format_md: string;
  output_format_md: string;
  constraints_md: string;
  difficulty: ProblemDifficulty;
  tags: string[];
  time_limit_ms: number;
  memory_limit_mb: number;
  total_marks: number;
  comparison_mode: ComparisonMode;
  float_tolerance: number;
  count_public_in_score: boolean;
  stop_on_first_fail: boolean;
  ai_weight_percent: number;
  judge_marking_notes: string;
  status: ProblemStatus;
  reference_verified_at: string | null;
  public_case_count: number;
  hidden_case_count: number;
  starter_codes: StarterCode[];
  test_cases: StaffTestCase[];
  reference_solution: ReferenceSolution | null;
  created_at: string;
  updated_at: string;
}

export interface BulkTestCaseImportResponse {
  imported_count: number;
  public_count: number;
  hidden_count: number;
}
