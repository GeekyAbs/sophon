import importlib
import tomllib
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent


def test_backend_package_skeleton_exists():
    for rel in (
        "sophon/__init__.py",
        "sophon/schemas.py",
        "sophon/data/__init__.py",
        "sophon/solar/__init__.py",
        "sophon/propagation/__init__.py",
        "sophon/risk/__init__.py",
        "sophon/evidence/__init__.py",
        "sophon/report/__init__.py",
        "sophon/orchestrator/__init__.py",
        "sophon/api/__init__.py",
        "data/events/README.md",
    ):
        assert (BACKEND / rel).is_file(), f"missing {rel}"

    for package in (
        "sophon",
        "sophon.data",
        "sophon.solar",
        "sophon.propagation",
        "sophon.risk",
        "sophon.evidence",
        "sophon.report",
        "sophon.orchestrator",
        "sophon.api",
    ):
        importlib.import_module(package)


def test_pyproject_declares_core_dependencies_and_risk_extra():
    config = tomllib.loads((BACKEND / "pyproject.toml").read_text())
    project = config["project"]
    assert project["requires-python"].startswith(">=3.11")

    deps = " ".join(project["dependencies"]).lower()
    for package in ("fastapi", "pydantic", "numpy", "scipy", "httpx", "redis", "psycopg"):
        assert package in deps, f"missing dependency {package}"

    risk_extra = " ".join(project["optional-dependencies"]["risk"]).lower()
    assert "pymsis" in risk_extra
    assert "sgp4" in risk_extra

    dev_extra = " ".join(project["optional-dependencies"]["dev"]).lower()
    assert "pytest" in dev_extra
    assert "ruff" in dev_extra


def test_env_example_covers_required_settings():
    text = (BACKEND / ".env.example").read_text()
    for key in (
        "REDIS_URL",
        "DATABASE_URL",
        "DONKI_API_KEY",
        "OPENROUTER_API_KEY",
        "OPENROUTER_MODEL",
        "OFFLINE_REPLAY",
    ):
        assert key in text


def test_event_readme_names_benchmark_event_window_and_cme():
    text = (BACKEND / "data/events/README.md").read_text()
    for needle in (
        "2024-05-10",
        "2024-05-07T00:00Z",
        "2024-05-13T00:00Z",
        "2024-05-08T05:36:00-CME-001",
        "2024-05-10T12:14Z",
    ):
        assert needle in text


def test_docker_compose_runs_redis_and_postgres():
    text = (BACKEND / "docker-compose.yml").read_text()
    assert "redis:7-alpine" in text
    assert "postgres:16-alpine" in text


def test_ci_workflow_uses_just_recipes():
    text = (ROOT / ".github/workflows/backend.yml").read_text()
    assert "extractions/setup-just" in text
    assert "just ci" in text
    assert "justfile" in text


def test_ci_workflow_runs_on_prs_and_main_pushes_only():
    text = (ROOT / ".github/workflows/backend.yml").read_text()
    assert "pull_request:" in text
    assert "branches: [main]" in text
    assert "workflow_dispatch:" in text
    assert "concurrency:" in text
    assert "cancel-in-progress: true" in text


def test_justfile_exposes_local_workflow_recipes():
    text = (ROOT / "justfile").read_text()
    for recipe in (
        "setup:",
        "lint:",
        "test *args:",
        "check:",
        "ci:",
        "compose-check:",
        "compose-up:",
        "compose-down:",
        "ui-dev:",
        "ui-build:",
    ):
        assert recipe in text
    assert "OFFLINE_REPLAY=1" in text
