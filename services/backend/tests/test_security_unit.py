import pytest

from app.core.config import Settings
from app.core.security import hash_password, verify_password


def test_password_hash_is_argon2_and_verifiable() -> None:
    password_hash = hash_password("SyntheticPass123!")
    assert password_hash.startswith("$argon2")
    assert verify_password("SyntheticPass123!", password_hash)
    assert not verify_password("wrong-password", password_hash)


def test_real_side_effects_are_disabled_by_default() -> None:
    settings = Settings(
        B2B_ENV="test",
        DATABASE_URL="sqlite://",
        B2B_ALLOW_REAL_SIDE_EFFECTS=False,
    )
    with pytest.raises(RuntimeError, match="真实外部副作用已禁用"):
        settings.assert_side_effects_allowed()


def test_test_environment_cannot_enable_real_side_effects() -> None:
    settings = Settings(
        B2B_ENV="test",
        DATABASE_URL="sqlite://",
        B2B_ALLOW_REAL_SIDE_EFFECTS=True,
    )
    with pytest.raises(RuntimeError, match="只有 production"):
        settings.assert_side_effects_allowed()
