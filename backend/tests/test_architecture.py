import ast
from importlib.util import resolve_name
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
APP_ROOT = BACKEND_ROOT / "app"


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    package = ".".join(path.relative_to(BACKEND_ROOT).parent.parts)
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = resolve_name("." * node.level + (node.module or ""), package)
            else:
                base = node.module or ""
            if base:
                modules.add(base)
                modules.update(f"{base}.{alias.name}" for alias in node.names)
    return modules


def _assert_imports_allowed(root: Path, forbidden_prefixes: tuple[str, ...]) -> None:
    paths = list(root.rglob("*.py"))
    assert paths, f"Missing or empty layer: {root}"
    for path in paths:
        for module in _imported_modules(path):
            for prefix in forbidden_prefixes:
                assert module != prefix and not module.startswith(prefix + "."), (
                    f"{path.relative_to(BACKEND_ROOT)} imports {module}"
                )


def test_domain_has_no_outward_dependencies() -> None:
    _assert_imports_allowed(
        APP_ROOT / "domain",
        (
            "app.application",
            "app.infrastructure",
            "app.presentation",
            "fastapi",
            "sqlalchemy",
            "pydantic",
            "jwt",
            "argon2",
        ),
    )


def test_application_depends_only_on_domain() -> None:
    _assert_imports_allowed(
        APP_ROOT / "application",
        (
            "app.infrastructure",
            "app.presentation",
            "fastapi",
            "sqlalchemy",
            "pydantic",
            "jwt",
            "argon2",
        ),
    )


def test_infrastructure_stays_out_of_presentation() -> None:
    _assert_imports_allowed(
        APP_ROOT / "infrastructure",
        ("app.presentation", "fastapi"),
    )


def test_relative_imports_are_resolved(tmp_path: Path) -> None:
    package = tmp_path / "app" / "domain"
    package.mkdir(parents=True)
    source = package / "example.py"
    source.write_text("from .. import infrastructure\n", encoding="utf-8")
    # Use a path relative to the actual backend root for module resolution.
    from unittest.mock import patch

    with patch(f"{__name__}.BACKEND_ROOT", tmp_path):
        assert "app.infrastructure" in _imported_modules(source)


def test_missing_layer_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(AssertionError, match="Missing or empty layer"):
        _assert_imports_allowed(tmp_path / "missing", ())
