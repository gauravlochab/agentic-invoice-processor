"""
Unit tests for security module (JWT, password hashing, RBAC).
"""
import pytest
from datetime import timedelta
from fastapi import HTTPException

from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
    check_role_permission,
    VALID_ROLES,
)


class TestPasswordHashing:
    """Test password hashing and verification."""

    def test_hash_password(self):
        """Test that passwords are hashed correctly."""
        password = "testpassword123"
        hashed = hash_password(password)
        assert hashed != password
        assert len(hashed) > 0

    def test_verify_password_success(self):
        """Test successful password verification."""
        password = "testpassword123"
        hashed = hash_password(password)
        assert verify_password(password, hashed) is True

    def test_verify_password_failure(self):
        """Test failed password verification with wrong password."""
        password = "testpassword123"
        wrong_password = "wrongpassword"
        hashed = hash_password(password)
        assert verify_password(wrong_password, hashed) is False


class TestJWT:
    """Test JWT token creation and decoding."""

    def test_create_access_token(self):
        """Test JWT token creation."""
        data = {"sub": "user123", "role": "admin"}
        token = create_access_token(data)
        assert isinstance(token, str)
        assert len(token) > 0

    def test_create_access_token_with_expiration(self):
        """Test JWT token creation with custom expiration."""
        data = {"sub": "user123"}
        expires_delta = timedelta(minutes=30)
        token = create_access_token(data, expires_delta)
        assert isinstance(token, str)

    def test_decode_access_token_success(self):
        """Test successful JWT token decoding."""
        data = {"sub": "user123", "role": "admin"}
        token = create_access_token(data)
        decoded = decode_access_token(token)
        assert decoded["sub"] == "user123"
        assert decoded["role"] == "admin"
        assert "exp" in decoded

    def test_decode_access_token_invalid(self):
        """Test JWT decoding with invalid token."""
        invalid_token = "invalid.token.here"
        with pytest.raises(HTTPException) as exc_info:
            decode_access_token(invalid_token)
        assert exc_info.value.status_code == 401


class TestRBAC:
    """Test role-based access control."""

    def test_check_role_permission_admin(self):
        """Test that admin has all permissions."""
        assert check_role_permission("admin", ["accuracy"]) is True
        assert check_role_permission("admin", ["compliance"]) is True
        assert check_role_permission("admin", ["senior"]) is True

    def test_check_role_permission_exact_match(self):
        """Test exact role match."""
        assert check_role_permission("accuracy", ["accuracy"]) is True
        assert check_role_permission("compliance", ["compliance"]) is True
        assert check_role_permission("senior", ["senior"]) is True

    def test_check_role_permission_in_list(self):
        """Test role in allowed list."""
        assert check_role_permission("accuracy", ["accuracy", "compliance"]) is True
        assert check_role_permission("compliance", ["accuracy", "compliance"]) is True

    def test_check_role_permission_denied(self):
        """Test role permission denied."""
        assert check_role_permission("accuracy", ["compliance"]) is False
        assert check_role_permission("compliance", ["senior"]) is False

    def test_valid_roles_list(self):
        """Test that VALID_ROLES contains expected roles."""
        assert "accuracy" in VALID_ROLES
        assert "compliance" in VALID_ROLES
        assert "senior" in VALID_ROLES
        assert "admin" in VALID_ROLES
        assert len(VALID_ROLES) == 4
