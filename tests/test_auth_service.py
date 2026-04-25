"""
Unit tests for the Auth service.
"""

import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from api.services.auth.auth_service import register_user, login_user


@pytest.mark.asyncio
class TestRegisterUser:
    async def test_register_success(self, db_session, test_user_data):
        """Test successful user registration."""
        with patch("api.services.auth.auth_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(JWT_SECRET_KEY="test-secret-key-not-for-production-use-32chars!")
            result = await register_user(db_session, test_user_data)
            assert "access_token" in result
            assert "refresh_token" in result
            assert result["user"]["email"] == test_user_data["email"]

    async def test_register_duplicate_email(self, db_session, test_user_data):
        """Test registration with duplicate email fails."""
        with patch("api.services.auth.auth_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(JWT_SECRET_KEY="test-secret-key-not-for-production-use-32chars!")
            await register_user(db_session, test_user_data)
            with pytest.raises(Exception):
                await register_user(db_session, test_user_data)


@pytest.mark.asyncio
class TestLoginUser:
    async def test_login_success(self, db_session, test_user_data):
        """Test successful login."""
        with patch("api.services.auth.auth_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(JWT_SECRET_KEY="test-secret-key-not-for-production-use-32chars!")
            await register_user(db_session, test_user_data)
            result = await login_user(
                db_session,
                test_user_data["email"],
                test_user_data["password"],
            )
            assert "access_token" in result
            assert result["user"]["email"] == test_user_data["email"]

    async def test_login_wrong_password(self, db_session, test_user_data):
        """Test login with wrong password fails."""
        with patch("api.services.auth.auth_service.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(JWT_SECRET_KEY="test-secret-key-not-for-production-use-32chars!")
            await register_user(db_session, test_user_data)
            with pytest.raises(Exception):
                await login_user(db_session, test_user_data["email"], "WrongPassword!")

    async def test_login_nonexistent_user(self, db_session):
        """Test login with non-existent user fails."""
        with pytest.raises(Exception):
            await login_user(db_session, "nobody@example.com", "password")
