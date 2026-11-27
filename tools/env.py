"""Locate the open-source EDA tools used by the labs.

Search order: the project-local `.tools/` folder (OSS CAD Suite, netlistsvg,
RISC-V GCC), then whatever is already on PATH.  Import `tool_env()` to get an
environment dict for subprocess calls, or run this file to print the PATH line
for your shell:

    eval "$(python3 tools/env.py)"
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".tools"


def local_bin_dirs() -> list[Path]:
    """Folders under .tools/ that hold executables, most specific first."""
    dirs = [LOCAL / "oss-cad-suite" / "bin", LOCAL / "node" / "node_modules" / ".bin"]
    dirs += sorted(LOCAL.glob("xpack-riscv-none-elf-gcc-*/bin"))
    return [d for d in dirs if d.is_dir()]


def tool_env(base: dict[str, str] | None = None) -> dict[str, str]:
    """Environment with the local tool folders in front of PATH."""
    env = dict(os.environ if base is None else base)
    extra = [str(d) for d in local_bin_dirs()]
    env["PATH"] = os.pathsep.join(extra + [env.get("PATH", "")])
    # Tools print English messages regardless of the user's locale, so the
    # captured logs in the book are reproducible.
    env.setdefault("LC_ALL", "C")
    return env


def which(name: str) -> str | None:
    return shutil.which(name, path=tool_env()["PATH"])


if __name__ == "__main__":
    print("export PATH=" + os.pathsep.join([str(d) for d in local_bin_dirs()] + ["$PATH"]))
