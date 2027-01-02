import ast
import asyncio
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError


def test_public_registration_cannot_assign_privileged_role():
    auth_path = (
        Path(__file__).resolve().parents[1] / "backend" / "app" / "routers" / "auth.py"
    )
    tree = ast.parse(auth_path.read_text())

    register = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.AsyncFunctionDef) and node.name == "register"
    )
    role_assignments = [
        keyword
        for node in ast.walk(register)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "User"
        for keyword in node.keywords
        if keyword.arg == "role"
    ]

    assert role_assignments
    assert all(
        isinstance(node.value, ast.Constant) and node.value.value == "viewer"
        for node in role_assignments
    )


def test_public_registration_ignores_requested_admin_role(monkeypatch):
    backend = Path(__file__).resolve().parents[1] / "backend"
    sys.path.insert(0, str(backend))
    from app.routers import auth

    class FakeSession:
        def __init__(self):
            self.user = None

        async def execute(self, _query):
            class Result:
                def scalar_one_or_none(self):
                    return None

            return Result()

        def add(self, user):
            self.user = user

        async def flush(self):
            return None

    session = FakeSession()
    monkeypatch.setattr(auth.pwd_context, "hash", lambda _password: "mocked-hash")
    request = auth.RegisterRequest(
        username="synthetic",
        email="synthetic@example.test",
        password="synthetic-password",
        role="admin",
    )

    result = asyncio.run(auth.register(request, session))

    assert result["id"]
    assert session.user.role == "viewer"


def test_public_registration_still_rejects_malformed_email():
    backend = Path(__file__).resolve().parents[1] / "backend"
    sys.path.insert(0, str(backend))
    from app.routers import auth

    with pytest.raises(ValidationError):
        auth.RegisterRequest(
            username="synthetic",
            email="not-an-email",
            password="synthetic-password",
        )
