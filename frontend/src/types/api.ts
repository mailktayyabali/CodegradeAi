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

export type ScoringMode = "PARTIAL" | "ALL_OR_NOTHING";
export type AggregationMode = "BEST" | "LAST";
export type IntegrityEventType = "TAB_HIDDEN" | "WINDOW_BLUR" | "PASTE" | "FULLSCREEN_EXIT";
export type SubmissionStatus = "QUEUED" | "RUNNING" | "FINISHED";

export interface PublicTestCase {
  id: string;
  ordinal: number;
  input_text: string;
  expected_output_text: string;
  explanation: string;
}

export interface StudentProblemDetail {
  id: string;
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
  starter_codes: StarterCode[];
  public_test_cases: PublicTestCase[];
}

export interface TestSummary {
  id: string;
  creator_id: string | null;
  title: string;
  opens_at: string;
  closes_at: string;
  duration_minutes: number;
  allowed_languages: string[];
  max_submissions_per_problem: number;
  scoring_mode: ScoringMode;
  aggregation_mode: AggregationMode;
  access_code: string;
  has_access_password: boolean;
  problem_count: number;
  enrollment_count: number;
  results_released_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface TestProblemItem {
  problem_id: string;
  title: string;
  slug: string;
  difficulty: ProblemDifficulty;
  display_order: number;
  marks: number;
  marks_override: number | null;
}

export interface TestDetail extends TestSummary {
  description: string;
  wrong_attempt_penalty: number;
  show_leaderboard: boolean;
  show_ai_feedback: boolean;
  problems: TestProblemItem[];
}

export interface TestAssignResponse {
  assigned_count: number;
  already_enrolled_count: number;
  not_found_emails: string[];
}

export interface LiveDraft {
  student_id: string;
  student_name: string;
  student_email: string;
  problem_id: string;
  problem_title: string;
  language: string;
  source_code: string;
  updated_at: string;
}

export interface IntegrityEvent {
  id: string;
  test_id: string;
  student_id: string;
  student_name: string;
  student_email: string;
  problem_id: string | null;
  event_type: IntegrityEventType;
  metadata_json: Record<string, unknown> | null;
  occurred_at: string;
}

export type AIJudgeStatus = "PENDING" | "COMPLETED" | "UNAVAILABLE" | "SKIPPED";
export type AIAssessment = "likely_correct" | "partially_correct" | "likely_incorrect";

export interface AIDetectedIssue {
  category: string;
  severity: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
  description: string;
}

export interface AIEvaluation {
  id: string;
  submission_id: string;
  status: AIJudgeStatus;
  model_name: string;
  prompt_version: string;
  assessment: AIAssessment | null;
  score: number | null;
  reasoning: string;
  detected_issues: AIDetectedIssue[];
  time_complexity: string;
  space_complexity: string;
  quality_notes: string;
  confidence: number | null;
  requires_human_review: boolean;
  raw_response: string;
  error_message: string | null;
  latency_ms: number;
  attempt_count: number;
  flagged_for_review: boolean;
  flag_reason: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface VerifiedTestCaseCandidate {
  category: string;
  rationale: string;
  stdin_input: string;
  expected_output: string;
  suggested_visibility: "PUBLIC" | "HIDDEN";
  time_ms: number;
  memory_kb: number;
}

export interface AITestCaseGenerateResponse {
  model_name: string;
  prompt_version: string;
  candidates: VerifiedTestCaseCandidate[];
  discarded_count: number;
  discarded_reasons: string[];
}

export interface StudentHintResponse {
  hint_text: string;
  hints_used: number;
  hints_remaining: number;
  max_hints: number;
  prompt_version: string;
}

export interface StaffSubmissionSummary {
  id: string;
  student_id: string;
  student_name: string;
  student_email: string;
  problem_id: string | null;
  problem_title: string;
  language: string;
  status: SubmissionStatus;
  verdict: string | null;
  passed_count: number;
  total_count: number;
  peak_time_ms: number;
  peak_memory_kb: number;
  flagged_for_review?: boolean;
  flag_reason?: string | null;
  ai_status?: AIJudgeStatus | null;
  ai_assessment?: AIAssessment | null;
  ai_score?: number | null;
  created_at: string;
  judged_at: string | null;
}

export interface StudentEnrollment {
  id: string;
  test_id: string;
  started_at: string | null;
  expires_at: string | null;
  submitted_at: string | null;
  auto_submitted: boolean;
}

export interface StudentTestSummary {
  id: string;
  title: string;
  description: string;
  opens_at: string;
  closes_at: string;
  duration_minutes: number;
  allowed_languages: string[];
  max_submissions_per_problem: number;
  problem_count: number;
  has_access_password: boolean;
  results_released_at: string | null;
  enrollment: StudentEnrollment;
  server_time: string;
}

export interface StudentTestProblemStatus {
  problem_id: string;
  title: string;
  difficulty: ProblemDifficulty;
  display_order: number;
  marks: number;
  progress: "NOT_ATTEMPTED" | "ATTEMPTED" | "SOLVED" | string;
  submission_count: number;
}

export interface StudentTestDetail extends StudentTestSummary {
  problems: StudentTestProblemStatus[];
}

export interface CodeDraft {
  problem_id: string;
  language: string;
  source_code: string;
  updated_at: string;
}

export interface StudentProblemInTest {
  problem: StudentProblemDetail;
  allowed_languages: string[];
  drafts: CodeDraft[];
  submission_count: number;
  max_submissions_per_problem: number;
  in_flight_submission_id: string | null;
  server_time: string;
  expires_at: string | null;
}

export interface RunCaseResult {
  label: string;
  is_custom: boolean;
  verdict: string;
  input_text: string;
  expected_output: string | null;
  actual_output: string;
  stderr: string;
  time_ms: number;
  memory_kb: number;
}

export interface RunCodeResponse {
  compile_status: string;
  compile_output: string;
  results: RunCaseResult[];
}

export interface StudentCaseResult {
  ordinal: number;
  is_public: boolean;
  verdict: string;
  time_ms: number | null;
  memory_kb: number | null;
  stderr: string | null;
}

export interface StudentSubmission {
  id: string;
  test_id: string | null;
  problem_id: string | null;
  language: string;
  status: SubmissionStatus;
  verdict: string | null;
  passed_count: number;
  total_count: number;
  peak_time_ms: number;
  peak_memory_kb: number;
  compile_output: string;
  case_results: StudentCaseResult[];
  created_at: string;
  judged_at: string | null;
}
