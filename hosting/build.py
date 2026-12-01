"""Build the dashboard and bundle the Python package for the browser worker."""

from pathlib import Path
from shutil import copy2, copytree, rmtree
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"


def build():
    if DIST.exists():
        rmtree(DIST)
    copytree(ROOT / "frontend", DIST)
    with ZipFile(DIST / "backend.zip", "w") as archive:
        for module in sorted((ROOT / "backend").rglob("*.py")):
            archive.write(module, module.relative_to(ROOT))

    runtime = DIST / "runtime"
    runtime.mkdir(exist_ok=True)
    for name in ("pyodide.js", "pyodide.asm.js", "pyodide.asm.wasm", "pyodide-lock.json", "python_stdlib.zip"):
        copy2(ROOT / "node_modules" / "pyodide" / name, runtime / name)
    for name in ("worker.js", "transport.js"):
        copy2(ROOT / "hosting" / name, DIST / name)


if __name__ == "__main__":
    build()
