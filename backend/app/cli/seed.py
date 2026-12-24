import argparse
import sys

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password, validate_password_strength
from app.db.base import utcnow
from app.db.session import SessionLocal
from app.models.enums import UserRole
from app.models.user import User
from app.services.settings_service import get_or_create_platform_settings

_email_adapter = TypeAdapter(EmailStr)


def seed_essentials(db: Session) -> bool:
    """
    Idempotently seed the initial Admin account (from environment variables)
    and default PlatformSettings.

    Returns True if a new admin user was created, False if updated/existing.
    """
    env = get_settings()
    admin_email = env.admin_email.lower().strip()
    admin_password = env.admin_password.strip()

    if not admin_email:
        raise RuntimeError("ADMIN_EMAIL must be configured.")

    try:
        admin_email = str(_email_adapter.validate_python(admin_email)).lower()
    except ValidationError as exc:
        raise RuntimeError(
            f"ADMIN_EMAIL '{admin_email}' is not a valid email address (avoid reserved TLDs like .local)."
        ) from exc

    if env.is_production and not admin_password:
        raise RuntimeError("ADMIN_PASSWORD must be set in production mode before seeding.")

    if not admin_password:
        raise RuntimeError(
            "ADMIN_PASSWORD is empty. Set ADMIN_PASSWORD in your environment before running seed."
        )

    validate_password_strength(admin_password)

    get_or_create_platform_settings(db)

    existing = db.query(User).filter(User.email == admin_email).first()
    if existing is None:
        admin_user = User(
            email=admin_email,
            full_name="Platform Administrator",
            role=UserRole.ADMIN,
            password_hash=hash_password(admin_password),
            is_active=True,
            email_verified_at=utcnow(),
        )
        db.add(admin_user)
        db.commit()
        return True

    if existing.role != UserRole.ADMIN:
        raise RuntimeError(f"Existing user {admin_email} is not an ADMIN.")

    if existing.email_verified_at is None:
        existing.email_verified_at = utcnow()
    existing.is_active = True
    db.commit()
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CodeGrade AI database seeder")
    parser.add_argument(
        "--essentials",
        action="store_true",
        help="Seed only initial admin account and platform settings.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Seed essentials plus full demo dataset (full 10-problem suite added in Phase 7).",
    )
    args = parser.parse_args(argv)

    if not args.essentials and not args.demo:
        parser.error("Specify --essentials or --demo.")

    with SessionLocal() as db:
        created = seed_essentials(db)
        print(f"Essentials seeded (admin_created={created}).")
        if args.demo:
            print("Note: Full 10-problem demo dataset will be populated in Phase 7.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
