"""Check the wrapper's direct runtime dependencies and imports stay GPL-library-free.

A complete distributable-license audit also needs an installed-environment
transitive scan and an independent Rust Cargo dependency audit.
"""

from pathlib import Path
import ast
import tomllib

ROOT = Path(__file__).resolve().parents[1]


def test_no_removed_direct_dependencies_or_runtime_imports():
    package = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    deps = [
        line.split(";")[0].split(">=")[0].split("==")[0].strip()
        for line in package["project"]["dependencies"]
    ]
    for bad in ("tensortrax", "felupe"):
        assert bad not in deps
    assert "jax" in deps
    for module in (ROOT / "src/rend").glob("*.py"):
        tree = ast.parse(module.read_text(encoding="utf-8"), filename=str(module))
        for item in ast.walk(tree):
            if isinstance(item, ast.Import):
                assert all(
                    alias.name.split(".")[0] not in ("felupe", "tensortrax") for alias in item.names
                )
            elif isinstance(item, ast.ImportFrom) and item.module:
                assert item.module.split(".")[0] not in ("felupe", "tensortrax")
