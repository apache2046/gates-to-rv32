"""Run one command with the course's tool PATH.

    python3 tools/x.py [-C dir] command args...

Used by the Makefiles' fallback and by the book builder; handy on the command
line when you did not `eval "$(python3 tools/env.py)"` in the current shell.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import tool_env  # noqa: E402


def main(argv: list[str]) -> int:
    cwd = None
    if argv[:1] == ["-C"]:
        cwd, argv = argv[1], argv[2:]
    if not argv:
        print(__doc__)
        return 2
    return subprocess.run(argv, cwd=cwd, env=tool_env()).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
