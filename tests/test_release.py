"""Tests for the release files: pinned requirements, the Dockerfiles, render.yaml (the API, CX-17, and the console,
CX-19), the smoke-test workflow, and no secrets anywhere in the repository."""
import os
import re
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version

import pytest
import yaml

from api_skeleton.app.settings import load_settings
from cortexhr.paths import ROOT

RUNTIME = {"fastapi", "uvicorn", "pydantic", "httpx", "pandas", "numpy", "scipy", "scikit-learn", "joblib", "lightgbm", "shap"}


def pins(path="requirements.txt") -> dict:
    out = {}
    for line in (ROOT / path).read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if line and not line.startswith("-r"):
            assert "==" in line, f"not pinned: {line}"
            name, ver = line.split("==")
            assert name.lower() not in out, f"listed twice: {name}"
            out[name.lower()] = ver
    return out


# ------------------------------------------------------------------ requirements
def test_runtime_requirements_are_all_pinned():
    p = pins()
    assert RUNTIME <= set(p) and len(p) == 33
    assert "statsmodels" not in p and "matplotlib" not in p and "jupyter" not in p   # development only
    dev = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
    assert "-r requirements.txt" in dev and "statsmodels==0.15.0" in dev


def test_pins_are_the_versions_the_tests_run_with():
    p = pins()
    try:
        here = version("pandas")
    except PackageNotFoundError:
        pytest.skip("pandas not installed")
    if here != p["pandas"]:
        pytest.skip(f"not the pinned environment (pandas {here}): the oldest-versions check")
    for name in RUNTIME:
        assert version(name) == p[name], name


def test_the_api_needs_no_development_library():
    """statsmodels and matplotlib are not in the image: the API must start without them (a top-level import of
    either in a module the API loads would crash the live service)."""
    code = ("import sys; sys.modules['statsmodels'] = None; sys.modules['matplotlib'] = None\n"
            "from fastapi.testclient import TestClient\nfrom api_skeleton.app.main import app\n"
            "with TestClient(app) as c:\n    assert c.post('/v1/pay/band', json={'role_id': 'R002', 'prior_experience_years': 4}).status_code == 200\n"
            "    assert c.get('/v1/forecast').status_code == 200\nprint('ok')")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0 and r.stdout.strip().endswith("ok"), r.stderr[-2000:]


# ------------------------------------------------------------------ the image
def test_dockerfile_builds_the_runtime_image():
    d = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"^FROM python:3\.13-slim$", d, re.M)
    assert "libgomp1" in d                                                    # LightGBM's OpenMP runtime
    assert d.index("COPY requirements.txt") < d.index("pip install -r requirements.txt") < d.index("COPY cortexhr ")
    for needed in ["cortexhr_helpers.py", "monitor.py", "cortexhr ./cortexhr", "api_skeleton ./api_skeleton", "models ./models",
                   "mock_services ./mock_services", "03_Data/csv ./03_Data/csv"]:
        assert needed in d, needed
    assert re.search(r"^USER cortexhr$", d, re.M) and "${PORT:-10000}" in d and "--host 0.0.0.0" in d


def test_dockerignore_keeps_private_and_bulky_files_out():
    ignored = (ROOT / ".dockerignore").read_text(encoding="utf-8").split()
    assert {"04_Validation_Vault", ".git", ".env", ".venv", "notebooks", "tests"} <= set(ignored)


# ------------------------------------------------------------------ Render
def test_render_blueprint():
    service = yaml.safe_load((ROOT / "render.yaml").read_text(encoding="utf-8"))["services"][0]
    assert (service["type"], service["runtime"], service["plan"], service["branch"]) == ("web", "docker", "free", "main")
    assert service["healthCheckPath"] == "/v1/health" and service["autoDeployTrigger"] == "commit"
    env = {v["key"]: str(v["value"]) for v in service["envVars"]}
    assert all(k.startswith("CORTEXHR_") for k in env) and "sync" not in str(service["envVars"])   # no secrets needed
    s = load_settings(env)                                                    # every value is valid
    assert (s.env, s.hr_url, s.today, s.threads) == ("production", "in-process", "2026-10-30", 2)


def test_smoke_workflow_runs_the_smoke_test_safely():
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "smoke-test.yml").read_text(encoding="utf-8"))
    on = wf.get("on", wf.get(True))                                          # YAML reads a bare `on:` as True
    assert "workflow_dispatch" in on and wf["permissions"] == {"contents": "read"}
    steps = wf["jobs"]["smoke"]["steps"]
    run = next(s for s in steps if "run" in s)
    assert "python smoke_test.py" in run["run"] and "${{" not in run["run"]  # input passed as env, not pasted into shell


# ------------------------------------------------------------------ the Insights Console (CX-19)
def test_console_requirements_are_pinned_and_agree_with_the_api():
    console = pins("console/requirements.txt")
    assert console["gradio"] == "6.30.0" and {"httpx", "fastapi", "uvicorn"} <= set(console)
    api = pins()
    shared = set(console) & set(api)
    assert {"fastapi", "uvicorn", "pydantic", "pandas", "numpy", "starlette"} <= shared
    assert all(console[n] == api[n] for n in shared), [n for n in shared if console[n] != api[n]]   # one environment
    assert "-r console/requirements.txt" in (ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
    try:
        version("gradio")
    except PackageNotFoundError:
        pytest.skip("Gradio is not installed here (the oldest-versions check)")
    for name in ["gradio", "gradio_client", "httpx", "fastapi", "uvicorn"]:   # what the console imports (as for the API)
        assert version(name) == console[name.lower()], name


def test_console_dockerfile_builds_a_small_image_from_the_console_folder():
    d = (ROOT / "console" / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"^FROM python:3\.13-slim$", d, re.M) and "GRADIO_ANALYTICS_ENABLED=False" in d
    assert d.index("COPY requirements.txt") < d.index("pip install -r console/requirements.txt") < d.index("COPY . console/")
    assert re.search(r"^USER cortexhr$", d, re.M) and "python -m console --host 0.0.0.0 --port ${PORT:-10000}" in d
    assert "libgomp1" not in d and "models" not in d                          # no models in the console
    ignored = (ROOT / "console" / ".dockerignore").read_text(encoding="utf-8").split()
    assert {"**/__pycache__", "make_examples.py"} <= set(ignored)


def test_render_blueprint_runs_the_console_next_to_the_api():
    api, console = yaml.safe_load((ROOT / "render.yaml").read_text(encoding="utf-8"))["services"]
    assert (api["name"], console["name"]) == ("cortexhr-api", "cortexhr-console")
    assert (console["type"], console["runtime"], console["plan"], console["branch"]) == ("web", "docker", "free", "main")
    assert console["dockerfilePath"] == "./console/Dockerfile" and console["dockerContext"] == "./console"
    assert console["healthCheckPath"] == "/healthz" and console["autoDeployTrigger"] == "commit"
    assert console["buildFilter"] == {"paths": ["console/**"]}               # rebuilt only when the console changes
    env = {e["key"]: e["value"] for e in console["envVars"]}
    assert env == {"CORTEXHR_API_URL": "https://cortexhr-api-xq7p.onrender.com"} and "sync" not in str(console["envVars"])
    from console.api import api_url                                           # the address is valid for the console
    assert api_url(env) == env["CORTEXHR_API_URL"]
    # the API skips a rebuild only for folders its image never copies
    ignored = api["buildFilter"]["ignoredPaths"]
    assert "console/**" in ignored
    copied = re.findall(r"^COPY (\S+)", (ROOT / "Dockerfile").read_text(encoding="utf-8"), re.M)
    assert not any(src.split("/")[0] + "/**" in ignored for src in copied), copied


# ------------------------------------------------------------------ no secrets
SECRET = re.compile("|".join([
    r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----",
    r"\bAKIA[0-9A-Z]{16}\b",                                    # AWS access key
    r"\bgh[pousr]_[A-Za-z0-9]{36}\b", r"\bgithub_pat_[A-Za-z0-9_]{40,}",
    r"\bhf_[A-Za-z0-9]{30,}\b",                                  # Hugging Face token
    r"\bsk-(?:proj-|ant-[a-z0-9]+-)?[A-Za-z0-9]{32,}",            # OpenAI / Anthropic style keys (not sk-toggleable__ CSS)
    r"\brnd_[A-Za-z0-9]{20,}\b",                                 # Render API key
    r"\bxox[abprs]-[A-Za-z0-9-]{10,}",                           # Slack
    r"(?i:password|passwd|secret|api_key|apikey|token)\s*[:=]\s*['\"][^'\"\s]{8,}['\"]",
]))
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "04_Validation_Vault", "Claude outputs"}


def repository_files():
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
        files = [ROOT / f for f in out if f]
        if files:
            return files
    except (OSError, subprocess.CalledProcessError):
        pass
    files = []
    for folder, dirs, names in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and "Validation_Vault" not in d]
        files += [os.path.join(folder, n) for n in names]
    return [ROOT / os.path.relpath(f, ROOT) for f in files]


def test_no_secret_is_in_the_repository():
    found = []
    for path in repository_files():
        if path.name == "test_release.py" or path.suffix in {".png", ".joblib", ".zip", ".pkl"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        found += [f"{path.relative_to(ROOT)}: {m.group(0)[:20]}..." for m in SECRET.finditer(text)]
    assert not found, found
    assert not (ROOT / ".env").exists() or ".env" in (ROOT / ".gitignore").read_text(encoding="utf-8")


def test_the_secret_scanner_catches_real_looking_secrets():
    fake = ("aws = 'AKIA" + "ABCDEFGHIJKLMNOP'\nhf_" + "a" * 34 + "\napi_key = \"" + "x" * 12 + "\"\nsk-proj-" + "Ab1" * 12)
    assert len(SECRET.findall(fake)) == 4
    assert not SECRET.findall('class="sk-toggleable__label sk-toggleable__label-arrow"')    # scikit-learn's HTML
