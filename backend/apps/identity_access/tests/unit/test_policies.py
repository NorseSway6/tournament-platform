import ast
from pathlib import Path

import pytest

from apps.identity_access.domain.policies import InvalidRegistrationError, normalize_registration


def test_registration_normalizes_identifiers():
    result = normalize_registration({"username": " Alice ", "email": " ALICE@example.com "})
    assert result["username"] == "Alice"
    assert result["email"] == "alice@example.com"
    assert result["phone"] is None


@pytest.mark.parametrize(
    "data",
    [
        {"username": "alice"},
        {"username": "alice@example.com", "phone": "+1234567890"},
        {"username": "  ", "telegram_id": 123},
    ],
)
def test_registration_rejects_invalid_identity(data):
    with pytest.raises(InvalidRegistrationError):
        normalize_registration(data)


def test_inner_layers_do_not_import_framework_or_outer_layers():
    root = Path(__file__).resolve().parents[2]
    for layer in ("domain", "application"):
        for file in (root / layer).rglob("*.py"):
            for node in ast.walk(ast.parse(file.read_text())):
                if isinstance(node, ast.ImportFrom):
                    modules = [node.module or ""]
                elif isinstance(node, ast.Import):
                    modules = [alias.name for alias in node.names]
                else:
                    continue
                forbidden = (
                    "django",
                    "ninja",
                    "config",
                    "apps.identity_access.infrastructure",
                    "apps.identity_access.presentation",
                    "apps.identity_access.models",
                )
                if layer == "domain":
                    forbidden += ("apps.identity_access.application",)
                assert not any(module.startswith(forbidden) for module in modules), file
