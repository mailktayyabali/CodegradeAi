from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.settings import DEFAULT_ENABLED_LANGUAGES, PlatformSettings


def get_or_create_platform_settings(db: Session) -> PlatformSettings:
    """Return singleton PlatformSettings row, creating defaults if missing."""
    row = db.get(PlatformSettings, 1)
    if row is not None:
        return row
    env = get_settings()
    row = PlatformSettings(
        id=1,
        enabled_languages=list(DEFAULT_ENABLED_LANGUAGES),
        max_time_limit_ms=5000,
        max_memory_limit_mb=512,
        max_runs_per_minute=20,
        ai_enabled=True,
        smtp_host=env.smtp_host,
        smtp_port=env.smtp_port,
        smtp_from_email=env.smtp_from_email,
        smtp_from_name=env.smtp_from_name,
        smtp_use_tls=env.smtp_use_tls,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row
