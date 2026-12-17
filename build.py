# Copyright (C) 2026 Aaron Linson
# This file is covered by the GNU General Public License, version 2 or later.
# See the file COPYING.txt for details.

"""Packages the NVDA add-on.

The shared code in core/ is copied into the add-on package at build time,
so there is only one copy of the citation rules in the project.

Usage: python build.py
Output: dist/scholasticWriting-<version>.nvda-addon
"""

import pathlib
import re
import shutil
import tempfile
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent
ADDON = ROOT / "addon"
CORE = ROOT / "core"
PACKAGE = pathlib.Path("globalPlugins") / "scholasticWriting"


def stage_addon(target: pathlib.Path) -> pathlib.Path:
	"""Copy addon/ plus core/*.py into target and return it."""
	if target.exists():
		shutil.rmtree(target)
	shutil.copytree(ADDON, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
	for src in CORE.glob("*.py"):
		shutil.copy2(src, target / PACKAGE / src.name)
	return target


def main():
	manifest = (ADDON / "manifest.ini").read_text(encoding="utf-8")
	version = re.search(r"^version\s*=\s*(\S+)", manifest, re.M).group(1)
	dist = ROOT / "dist"
	dist.mkdir(exist_ok=True)
	out = dist / f"scholasticWriting-{version}.nvda-addon"
	with tempfile.TemporaryDirectory() as tmp:
		stage = stage_addon(pathlib.Path(tmp) / "addon")
		with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
			for path in sorted(stage.rglob("*")):
				if path.is_file():
					z.write(path, path.relative_to(stage).as_posix())
	print(f"Built {out}")


if __name__ == "__main__":
	main()
