"""Start the local UI, or run the bundled Lean smoke test with --check."""
import json
import os
from pathlib import Path
import sys

from qtrail import leancheck, web


def main():
    root = Path(__file__).resolve().parent
    # Only look for a real local binary, never install, run elan or change the user's shell.
    bins = [root / ".toolchains" / "lean-4.37.1-darwin_aarch64" / "bin",
            Path.home() / ".elan" / "toolchains" / "leanprover--lean4---v4.37.1" / "bin"]
    for directory in bins:
        if (directory / ("lean.exe" if os.name == "nt" else "lean")).is_file():
            os.environ["PATH"] = str(directory) + os.pathsep + os.environ.get("PATH", "")
            break
    if sys.argv[1:2] == ["--collaborate"]:
        from qtrail.collaborate import main as collaborate
        return collaborate(sys.argv[2:])
    if sys.argv[1:2] == ["--align"]:
        from qtrail.alignment import main as align
        return align(sys.argv[2:])
    if sys.argv[1:2] == ["--assist"]:
        from qtrail.assist import main as assist
        return assist(sys.argv[2:])
    if sys.argv[1:2] == ["--prove"]:
        from qtrail.prove_cli import main as prove
        return prove(sys.argv[2:])
    if sys.argv[1:] == ["--check"]:
        result = leancheck.run()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["status"] == "checked" else 1
    return web.main()


if __name__ == "__main__":
    raise SystemExit(main())
