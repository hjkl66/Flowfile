"""Tests for auth/password module - password validation functions."""

import pytest

from flowfile_core.auth.password import (
    DEFAULT_PASSWORD_MIN_LENGTH,
    PasswordValidationError,
    get_password_hash,
    get_password_requirements,
    validate_password,
    validate_password_or_raise,
    verify_password,
)

_POLICY_ENV = (
    "FLOWFILE_PASSWORD_MIN_LENGTH",
    "FLOWFILE_PASSWORD_REQUIRE_NUMBER",
    "FLOWFILE_PASSWORD_REQUIRE_SPECIAL",
    "FLOWFILE_PASSWORD_REQUIRE_COMPLEXITY",
)


@pytest.fixture(autouse=True)
def _weak_policy(monkeypatch):
    """Run each test against the weak default policy unless it sets env vars."""
    for var in _POLICY_ENV:
        monkeypatch.delenv(var, raising=False)


class TestPasswordDefaults:
    """The default policy accepts any non-empty password (intranet-friendly)."""

    def test_default_min_length(self):
        assert DEFAULT_PASSWORD_MIN_LENGTH == 1

    def test_default_requirements(self):
        requirements = get_password_requirements()
        assert requirements["min_length"] == 1
        assert requirements["require_number"] is False
        assert requirements["require_special"] is False
        assert "special_chars" in requirements

    @pytest.mark.parametrize("password", ["1", "123456", "abc", "密码", "A1!aaaaa"])
    def test_weak_passwords_accepted(self, password):
        is_valid, msg = validate_password(password)
        assert is_valid is True
        assert msg == ""

    def test_empty_password_rejected(self):
        is_valid, msg = validate_password("")
        assert is_valid is False
        assert "must not be empty" in msg


class TestPolicyFromEnv:
    """Stricter rules can be opted into with FLOWFILE_PASSWORD_* variables."""

    def test_min_length_from_env(self, monkeypatch):
        monkeypatch.setenv("FLOWFILE_PASSWORD_MIN_LENGTH", "8")
        assert get_password_requirements()["min_length"] == 8
        is_valid, msg = validate_password("Sh0rt!")
        assert is_valid is False
        assert "at least 8 characters" in msg
        assert validate_password("Pass1!ab")[0] is True
        assert validate_password("Pa1!abc")[0] is False

    def test_require_number(self, monkeypatch):
        monkeypatch.setenv("FLOWFILE_PASSWORD_REQUIRE_NUMBER", "1")
        is_valid, msg = validate_password("NoNumber!@#")
        assert is_valid is False
        assert "at least one number" in msg
        assert validate_password("GoodPass1!")[0] is True

    def test_require_special(self, monkeypatch):
        monkeypatch.setenv("FLOWFILE_PASSWORD_REQUIRE_SPECIAL", "true")
        is_valid, msg = validate_password("NoSpecial123")
        assert is_valid is False
        assert "at least one special character" in msg
        assert validate_password("GoodPass1!")[0] is True

    def test_complexity_flag_turns_both_on(self, monkeypatch):
        monkeypatch.setenv("FLOWFILE_PASSWORD_REQUIRE_COMPLEXITY", "yes")
        requirements = get_password_requirements()
        assert requirements["require_number"] is True
        assert requirements["require_special"] is True

    def test_various_special_chars(self, monkeypatch):
        monkeypatch.setenv("FLOWFILE_PASSWORD_REQUIRE_COMPLEXITY", "1")
        special_chars = "!@#$%^&*()_+-=[]{}|;:,.<>?"
        for char in special_chars:
            pw = f"Password1{char}"
            is_valid, _ = validate_password(pw)
            assert is_valid is True, f"Special char '{char}' should be accepted"


class TestValidatePasswordOrRaise:
    """Test validate_password_or_raise function."""

    def test_valid_password_no_raise(self):
        # Should not raise
        validate_password_or_raise("ValidPass1!")

    def test_empty_password_raises(self):
        with pytest.raises(PasswordValidationError):
            validate_password_or_raise("")

    def test_invalid_password_error_message(self, monkeypatch):
        monkeypatch.setenv("FLOWFILE_PASSWORD_MIN_LENGTH", "8")
        with pytest.raises(PasswordValidationError, match="at least 8 characters"):
            validate_password_or_raise("Sh0rt!")


class TestVerifyPassword:
    """Test verify_password function."""

    def test_verify_correct(self):
        hashed = get_password_hash("TestPass1!")
        assert verify_password("TestPass1!", hashed) is True

    def test_verify_incorrect(self):
        hashed = get_password_hash("TestPass1!")
        assert verify_password("WrongPass1!", hashed) is False


class TestGetPasswordHash:
    """Test get_password_hash function."""

    def test_returns_string(self):
        result = get_password_hash("TestPass1!")
        assert isinstance(result, str)

    def test_returns_bcrypt_hash(self):
        result = get_password_hash("TestPass1!")
        assert result.startswith("$2b$")

    def test_different_salts(self):
        h1 = get_password_hash("SamePass1!")
        h2 = get_password_hash("SamePass1!")
        assert h1 != h2
