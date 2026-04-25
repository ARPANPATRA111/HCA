"""
Unit tests for security module.
"""

import pytest

from api.core.security import hash_password, verify_password, validate_password_strength


class TestPasswordHashing:
    def test_hash_and_verify(self):
        raw = "SecureP@ss123!"
        hashed = hash_password(raw)
        assert hashed != raw
        assert verify_password(raw, hashed)

    def test_wrong_password(self):
        hashed = hash_password("CorrectPassword1!")
        assert not verify_password("WrongPassword1!", hashed)

    def test_different_hashes(self):
        h1 = hash_password("SameP@ss123!")
        h2 = hash_password("SameP@ss123!")
        # bcrypt should produce different salts
        assert h1 != h2


class TestPasswordStrength:
    def test_strong_password(self):
        is_valid, errors = validate_password_strength("Str0ng!P@ssw0rd")
        assert is_valid
        assert len(errors) == 0

    def test_too_short(self):
        is_valid, errors = validate_password_strength("Sh0rt!")
        assert not is_valid
        assert any("length" in e.lower() or "character" in e.lower() or "8" in e for e in errors)

    def test_no_uppercase(self):
        is_valid, errors = validate_password_strength("nouppercase123!")
        assert not is_valid

    def test_no_digit(self):
        is_valid, errors = validate_password_strength("NoDigitsHere!!")
        assert not is_valid

    def test_no_special_char(self):
        is_valid, errors = validate_password_strength("NoSpecial123")
        assert not is_valid
