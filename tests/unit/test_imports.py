"""M1-AC-01: no inference runtime imports in ``src/voxforge``."""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

SRC_ROOT = Path(__file__).resolve().parents[2] / "src" / "voxforge"
FORBIDDEN = {"torch", "transformers", "onnxruntime", "torchao", "pocket_tts"}
TEXT_NORM_FORBIDDEN_PREFIXES = (
    "voxforge.engines",
    "voxforge.api",
    "voxforge.synthesis",
    "voxforge.voices",
    "voxforge.observability",
)


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                modules.add(node.module)
            elif node.module:
                modules.add(node.module)
    return modules


def test_no_forbidden_imports_in_source_tree() -> None:
    offenders: list[str] = []
    for path in sorted(SRC_ROOT.rglob("*.py")):
        for module in _imported_modules(path):
            root = module.split(".")[0]
            if root in FORBIDDEN:
                offenders.append(f"{path.relative_to(SRC_ROOT)}: {module}")
    assert offenders == []


def test_text_norm_is_decoupled_from_engines_and_api() -> None:
    offenders: list[str] = []
    text_norm_dir = SRC_ROOT / "text_norm"
    for path in sorted(text_norm_dir.glob("*.py")):
        for module in _imported_modules(path):
            if module.split(".")[0] in FORBIDDEN:
                offenders.append(f"{path.name}: {module}")
            if any(
                module == prefix or module.startswith(prefix + ".")
                for prefix in TEXT_NORM_FORBIDDEN_PREFIXES
            ):
                offenders.append(f"{path.name}: {module}")
    assert offenders == []


def test_sys_modules_after_importing_every_voxforge_module() -> None:
    script = """
import pkgutil
import sys
import importlib
import voxforge

for info in pkgutil.walk_packages(voxforge.__path__, prefix="voxforge."):
    importlib.import_module(info.name)

forbidden = {"torch", "transformers", "onnxruntime", "torchao", "pocket_tts"}
loaded = sorted(
    name for name in sys.modules
    if name.split(".")[0] in forbidden
)
if loaded:
    print("FORBIDDEN_LOADED:" + ",".join(loaded))
    raise SystemExit(1)
print("OK")
"""
    env = {
        "PYTHONPATH": str(SRC_ROOT.parent),
        "PATH": "/usr/bin:/bin",
        "HOME": "/tmp",
    }
    completed = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "OK" in completed.stdout
