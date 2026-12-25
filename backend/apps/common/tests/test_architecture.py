import ast
from pathlib import Path

import pytest
from django.apps import apps
from django.db import connection

ROOT = Path(__file__).resolve().parents[2]


def test_domain_and_application_layers_do_not_import_framework_or_outer_layers():
    for module in ROOT.iterdir():
        for layer in ("domain", "application"):
            for file in (module / layer).rglob("*.py"):
                for node in ast.walk(ast.parse(file.read_text())):
                    if isinstance(node, ast.ImportFrom):
                        imports = [node.module or ""]
                    elif isinstance(node, ast.Import):
                        imports = [item.name for item in node.names]
                    else:
                        continue
                    for name in imports:
                        assert not name.startswith(("django", "ninja", "config", "bootstrap")), (
                            file,
                            name,
                        )
                        assert ".infrastructure" not in name and ".presentation" not in name, (
                            file,
                            name,
                        )
                        assert ".models" not in name, (file, name)
                        if layer == "domain":
                            assert ".application" not in name, (file, name)


@pytest.mark.django_db
def test_transferred_models_keep_original_tables():
    models = {
        ("registrations", "TournamentEntry"): "teams_tournamententry",
        ("registrations", "EntryPlayer"): "teams_entryplayer",
        ("registrations", "MatchLineup"): "matches_matchlineup",
        ("registrations", "MatchLineupPlayer"): "matches_matchlineupplayer",
        ("schedule", "Venue"): "matches_venue",
        ("schedule", "MatchOfficial"): "matches_matchofficial",
        ("audit", "ProtocolCorrectionAudit"): "matches_protocolcorrectionaudit",
    }
    tables = set(connection.introspection.table_names())
    for (app, model), table in models.items():
        assert apps.get_model(app, model)._meta.db_table == table
        assert table in tables
        assert f"{app}_{model.lower()}" not in tables


def test_infrastructure_does_not_import_composition_root():
    for path in [
        *ROOT.glob("*/infrastructure"),
        ROOT.parent / "devtools" / "infrastructure",
        ROOT.parent / "devtools" / "application",
    ]:
        for file in path.rglob("*.py"):
            for node in ast.walk(ast.parse(file.read_text())):
                if isinstance(node, ast.ImportFrom):
                    names = [node.module or ""]
                elif isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                else:
                    continue
                assert not any(name.startswith(("config", "bootstrap")) for name in names), file


def test_config_has_only_django_entrypoints():
    assert {path.name for path in (ROOT.parent / "config").glob("*.py")} == {
        "__init__.py",
        "settings.py",
        "urls.py",
        "asgi.py",
        "wsgi.py",
    }


def test_legacy_directories_have_been_removed():
    for module in ROOT.iterdir():
        if not module.is_dir():
            continue
        for name in ("api", "schemas", "services"):
            assert not (module / name).exists()
    assert not (ROOT / "tournaments" / "management").exists()
    for module in ("matches", "tournaments"):
        assert not (ROOT / module / "models").is_dir()
        assert (ROOT / module / "models.py").is_file()


def test_bootstrap_container_does_not_import_presentation():
    bootstrap = ROOT.parent / "bootstrap"
    for path in [bootstrap / "container.py", *(bootstrap / "modules").glob("*.py")]:
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            elif isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            else:
                continue
            assert not any(".presentation" in name or name == "bootstrap.api" for name in names), (
                path
            )


def test_only_historical_model_submodules_remain():
    expected = {
        "identity_access": {"__init__.py", "user.py"},
        "teams": {"__init__.py", "player.py"},
    }
    for path in ROOT.glob("*/models"):
        assert path.parent.name in expected
        assert {file.name for file in path.glob("*.py")} == expected[path.parent.name]
