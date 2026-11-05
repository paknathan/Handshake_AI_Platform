"""
Guards that keep the code decoupled. They read the source, so a shortcut like "just query from the
router" or "import the assistant from a model" fails the build instead of slowly eroding the structure.

The dependency rule (an arrow means "may import"):

    main ──► apps ──► routers ──► services ──► models ──► core
                          │            │          ▲          ▲
                          │            ├─► schemas ┘          │
                          │            └─► assistant ─────────┘   (only services/assistant_service.py)
    tools, evals ──► (anything above, never the other way round)

core is the kernel (settings, MongoDB access, domain errors) and imports nothing of ours. models and
schemas describe data. services hold the rules and know nothing about HTTP. routers speak HTTP and call
services. apps assemble routers into runnable services. assistant is the AI part: it uses the platform
through services/models, and the platform reaches it only through services/assistant_service.py.
tools (seeding, migration) and evals (Part B/C evidence) are scripts run by hand; nothing imports them.
"""
import ast
import pathlib
import re

BACKEND = pathlib.Path(__file__).resolve().parents[1]

PACKAGES = {"core", "models", "schemas", "services", "assistant", "routers", "apps", "tools", "evals"}
PROJECT = PACKAGES | {"main"}

# Which of OUR packages each package may import (itself is always allowed).
ALLOWED = {
    "core": set(),
    "models": {"core"},
    "schemas": {"models"},
    "services": {"core", "models", "schemas"},
    "assistant": {"core", "models", "schemas", "services"},
    "routers": {"core", "models", "schemas", "services"},
    "apps": {"core", "routers", "services"},
    "tools": {"core", "models", "services"},
    "evals": {"core", "models", "schemas", "services", "assistant"},
}
# The one place the platform is allowed to reach into the assistant package.
EXTRA_ALLOWED = {("services", "assistant_service.py"): {"assistant"}}


def _files(package: str):
    return sorted((BACKEND / package).rglob("*.py"))


def _imports(path: pathlib.Path) -> set[str]:
    """Top-level module names imported by a file."""
    found = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module.split(".")[0])
    return found


def test_every_package_only_imports_the_layers_beneath_it():
    problems = []
    for package, allowed in ALLOWED.items():
        for path in _files(package):
            allowed_here = allowed | {package} | EXTRA_ALLOWED.get((package, path.name), set())
            for module in sorted((_imports(path) & PROJECT) - allowed_here):
                problems.append(f"{package}/{path.name} imports {module}")
    assert not problems, "layering broken:\n  " + "\n  ".join(problems)


def test_main_only_assembles_apps_and_routers():
    assert (_imports(BACKEND / "main.py") & PROJECT) <= {"apps", "routers"}


def test_nothing_in_the_running_platform_imports_the_scripts():
    for package in ("core", "models", "schemas", "services", "assistant", "routers", "apps"):
        for path in _files(package):
            assert not ({"tools", "evals"} & _imports(path)), f"{package}/{path.name} imports a script package"


def test_only_the_assistant_service_touches_the_assistant_package():
    """The platform can be read, tested and run without knowing how the assistant works."""
    for package in ("core", "models", "schemas", "services", "routers", "apps"):
        for path in _files(package):
            if (package, path.name) == ("services", "assistant_service.py"):
                continue
            assert "assistant" not in _imports(path), f"{package}/{path.name} imports the assistant package"


def test_the_business_layers_know_nothing_about_http():
    for package in ("core", "models", "schemas", "services", "assistant"):
        for path in _files(package):
            assert not ({"fastapi", "starlette"} & _imports(path)), f"{package}/{path.name} imports the web framework"


def test_routers_do_not_touch_the_database_directly():
    forbidden = re.compile(r"\bdb\.(add|commit|query|execute|scalar|scalars|get|delete|refresh|rollback|flush)\b|\bselect\(")
    for path in _files("routers"):
        assert not forbidden.search(path.read_text()), f"{path.name} talks to the database; move it into a service"


def test_routers_do_not_open_files_or_raise_http_errors_themselves():
    for path in _files("routers"):
        text = path.read_text()
        assert "HTTPException" not in text, f"{path.name}: raise a DomainError from the service instead"
        assert not re.search(r"\bopen\(|\.write_bytes\(|os\.remove|shutil", text), f"{path.name} handles files; use services.storage"


def test_only_core_config_reads_the_environment():
    for package in ("core", "models", "schemas", "services", "routers", "apps"):
        for path in _files(package):
            if (package, path.name) == ("core", "config.py"):
                continue
            assert not re.search(r"os\.(environ|getenv)", path.read_text()), f"{package}/{path.name} reads the environment; use core.config.settings"
