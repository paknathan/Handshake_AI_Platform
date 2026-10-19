"""
Guards that keep the layers separate (routers -> services -> models/db).
They read the source, so a shortcut like "just query from the router" fails the
build instead of slowly eroding the structure.
"""
import ast
import pathlib
import re

BACKEND = pathlib.Path(__file__).resolve().parents[1]


def _py(folder: str):
    return sorted((BACKEND / folder).glob("*.py"))


def _imported_modules(path: pathlib.Path) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module.split(".")[0])
    return found


def test_services_know_nothing_about_http():
    for path in _py("services"):
        assert not ({"fastapi", "starlette"} & _imported_modules(path)), f"{path.name} imports the web framework"


def test_routers_do_not_touch_the_database_directly():
    forbidden = re.compile(r"\bdb\.(add|commit|query|execute|scalar|scalars|get|delete|refresh|rollback|flush)\b|\bselect\(")
    for path in _py("routers"):
        assert not forbidden.search(path.read_text()), f"{path.name} talks to the database; move it into a service"


def test_routers_do_not_open_files_or_raise_http_errors_themselves():
    for path in _py("routers"):
        text = path.read_text()
        assert "HTTPException" not in text, f"{path.name}: raise a DomainError from the service instead"
        assert not re.search(r"\bopen\(|\.write_bytes\(|os\.remove|shutil", text), f"{path.name} handles files; use services.storage"


def test_models_and_schemas_do_not_depend_on_upper_layers():
    for folder in ("models", "schemas"):
        for path in _py(folder):
            assert not ({"services", "routers", "dependencies"} & _imported_modules(path)), f"{folder}/{path.name} imports an upper layer"


def test_only_config_reads_the_environment():
    app_files = _py("routers") + _py("services") + _py("models") + _py("schemas") + [BACKEND / "db.py", BACKEND / "main.py", BACKEND / "dependencies.py"]
    for path in app_files:
        assert not re.search(r"os\.(environ|getenv)", path.read_text()), f"{path.name} reads the environment; use config.settings"
