from enum import StrEnum


class UserRole(StrEnum):
    ADMIN = "ADMIN"
    TEACHER = "TEACHER"
    STUDENT = "STUDENT"


class AuthTokenType(StrEnum):
    EMAIL_VERIFY = "EMAIL_VERIFY"
    PASSWORD_RESET = "PASSWORD_RESET"
    ACCOUNT_INVITE = "ACCOUNT_INVITE"


class EmailStatus(StrEnum):
    QUEUED = "QUEUED"
    SENT = "SENT"
    FAILED = "FAILED"


class EmailTemplateType(StrEnum):
    WELCOME_INVITE = "WELCOME_INVITE"
    EMAIL_VERIFICATION = "EMAIL_VERIFICATION"
    PASSWORD_RESET = "PASSWORD_RESET"
    TEST_ASSIGNED = "TEST_ASSIGNED"
    SUBMISSION_RECEIVED = "SUBMISSION_RECEIVED"
    RESULTS_RELEASED = "RESULTS_RELEASED"


class ComparisonMode(StrEnum):
    IGNORE_TRAILING_WHITESPACE = "IGNORE_TRAILING_WHITESPACE"
    EXACT = "EXACT"
    TOKEN = "TOKEN"
    FLOAT_TOLERANCE = "FLOAT_TOLERANCE"


class SubmissionStatus(StrEnum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    FINISHED = "FINISHED"


class Verdict(StrEnum):
    AC = "AC"
    WA = "WA"
    CE = "CE"
    RE = "RE"
    TLE = "TLE"
    MLE = "MLE"
    OLE = "OLE"
    IE = "IE"


class ProblemDifficulty(StrEnum):
    EASY = "EASY"
    MEDIUM = "MEDIUM"
    HARD = "HARD"


class ProblemStatus(StrEnum):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
    ARCHIVED = "ARCHIVED"


class ScoringMode(StrEnum):
    PARTIAL = "PARTIAL"
    ALL_OR_NOTHING = "ALL_OR_NOTHING"


class AggregationMode(StrEnum):
    BEST = "BEST"
    LAST = "LAST"


class IntegrityEventType(StrEnum):
    TAB_HIDDEN = "TAB_HIDDEN"
    WINDOW_BLUR = "WINDOW_BLUR"
    PASTE = "PASTE"
    FULLSCREEN_EXIT = "FULLSCREEN_EXIT"
