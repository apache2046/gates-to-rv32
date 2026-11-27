"""Run several commands in one lab folder and print each result (authoring aid).

    python3 tools/trylab.py labs/c01_hello "make sim-mux2" "make lint-mux2" [--max 40]

Long outputs are shortened to the first and last lines.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import ROOT, tool_env  # noqa: E402


def main(argv: list[str]) -> int:
    limit = 40
    if "--max" in argv:
        k = argv.index("--max")
        limit = int(argv[k + 1])
        del argv[k:k + 2]
    folder = ROOT / argv[0]
    for cmd in argv[1:]:
        r = subprocess.run(cmd, shell=True, cwd=folder, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        lines = r.stdout.decode("utf-8", "replace").rstrip().replace(str(ROOT) + "/", "").split("\n")
        if len(lines) > limit:
            head = limit * 2 // 3
            lines = lines[:head] + [f"   … ({len(lines) - limit} lines cut) …"] + lines[-(limit - head):]
        print(f"\n━━ $ {cmd}   (rc={r.returncode})")
        print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
