"""Password hashing and verification utilities."""

import os
import re

from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Weak by default for trusted/intranet installs; opt into stricter rules with the
# FLOWFILE_PASSWORD_* environment variables (see .env.example).
DEFAULT_PASSWORD_MIN_LENGTH = 1
SPECIAL_CHARS = "!@#$%^&*()_+-=[]{}|;:,.<>?"
_SPECIAL_RE = re.compile(r"[!@#$%^&*()_+\-=\[\]{}|;:,.<>?]")
_TRUTHY = ("1", "true", "yes", "on")


def _env_flag(name: str) -> bool:
    return (os.environ.get(name) or "").strip().lower() in _TRUTHY


def _env_min_length() -> int:
    raw = (os.environ.get("FLOWFILE_PASSWORD_MIN_LENGTH") or "").strip()
    if not raw:
        return DEFAULT_PASSWORD_MIN_LENGTH
    try:
        return max(1, int(raw))
    except ValueError:
        return DEFAULT_PASSWORD_MIN_LENGTH


def get_password_requirements() -> dict:
    """The active password policy, read from the environment on each call."""
    complexity = _env_flag("FLOWFILE_PASSWORD_REQUIRE_COMPLEXITY")
    return {
        "min_length": _env_min_length(),
        "require_number": complexity or _env_flag("FLOWFILE_PASSWORD_REQUIRE_NUMBER"),
        "require_special": complexity or _env_flag("FLOWFILE_PASSWORD_REQUIRE_SPECIAL"),
        "special_chars": SPECIAL_CHARS,
    }


class PasswordValidationError(Exception):
    """Raised when password doesn't meet requirements."""

    pass


def validate_password(password: str) -> tuple[bool, str]:
    """Validate password against the active password policy.

    Args:
        password: The plain text password to validate

    Returns:
        Tuple of (is_valid, error_message)
    """
    requirements = get_password_requirements()
    min_length = requirements["min_length"]

    if len(password or "") < min_length:
        if min_length <= 1:
            return False, "Password must not be empty"
        return False, f"Password must be at least {min_length} characters long"

    if requirements["require_number"] and not re.search(r"\d", password):
        return False, "Password must contain at least one number"

    if requirements["require_special"] and not _SPECIAL_RE.search(password):
        return False, f"Password must contain at least one special character ({requirements['special_chars']})"

    return True, ""


def validate_password_or_raise(password: str) -> None:
    """
    Validate password and raise exception if invalid.

    Args:
        password: The plain text password to validate

    Raises:
        PasswordValidationError: If password doesn't meet requirements
    """
    is_valid, error_message = validate_password(password)
    if not is_valid:
        raise PasswordValidationError(error_message)


def verify_password(plain: str, hashed: str) -> bool:
    """
    Verify a plain password against a hashed password.

    Args:
        plain: The plain text password
        hashed: The hashed password to verify against

    Returns:
        True if the password matches, False otherwise
    """
    return pwd_context.verify(plain, hashed)


def get_password_hash(password: str) -> str:
    """
    Hash a plain text password.

    Args:
        password: The plain text password to hash

    Returns:
        The hashed password
    """
    return pwd_context.hash(password)
