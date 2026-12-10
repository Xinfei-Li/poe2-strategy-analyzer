"""Fail closed when packaging an unexported development tree."""
import json
from pathlib import Path
from setuptools import setup
from setuptools.command.build_py import build_py

root = Path(__file__).parent
manifest = root / "PUBLIC_FILES.json"
if not manifest.is_file():
    raise RuntimeError("Build only the reviewed offline export: python tools/export_offline.py --out <new-directory>")
allowed = set(json.loads(manifest.read_text(encoding="utf-8"))["files"])
extra_modules = {p.relative_to(root).as_posix() for p in (root / "analyzer").glob("*.py")} - allowed
if extra_modules:
    raise RuntimeError("Non-public modules present; export a clean offline source tree before building")
class AssetDataOnly(build_py):
    def find_package_modules(self, package, package_dir):
        if package == "analyzer.assets":
            return []
        return super().find_package_modules(package, package_dir)


setup(cmdclass={"build_py": AssetDataOnly})
