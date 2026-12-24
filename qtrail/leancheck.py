"""Run pinned examples or bounded, server-built certificates. No HTTP- or model-supplied command fields."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from .guard import unsecret

SOURCE = Path(__file__).with_name("lean") / "Examples.lean"
PIN = "bc2eb03bf6f6a0693d200cc2afe1a2ad98377f161e6a4d3e10f5d4ae65bd5357"
STANDARD = {"propext", "Classical.choice", "Quot.sound"}
NAMES = ("qtThird", "qtSquare", "qtCube")
LABEL = {"not_run": "未运行", "missing": "未找到本地 Lean", "shim": "仅发现版本管理器，未运行",
         "source_mismatch": "预置源码校验失败", "timeout": "超时", "failed": "执行失败",
         "unknown": "依赖或版本无法确认", "untrusted": "含占位或未许可公理",
         "checked": "固定小例检查通过", "oversize": "输出超过上限"}
LIMIT = 8192


def source():
    if SOURCE.is_symlink() or not SOURCE.is_file():
        return None
    with SOURCE.open("rb") as f:
        data = f.read(4097)
    return data if hashlib.sha256(data).hexdigest() == PIN else None


def empty():
    data = source()
    statements = {} if not data else {
        line.split()[1]: line.split(" := by")[0]
        for line in data.decode().splitlines() if line.startswith("theorem ")}
    return {"status": "not_run" if data else "source_mismatch", "commands": [],
            "version": None, "statements": statements, "source_sha256": PIN if data else None,
            "dependencies": {n: None for n in NAMES}, "scope": "仅限三个固定小例，不证明 #850，也不验证用户输入。"}


def classify(text, name):
    """Accept exactly one complete axiom report for this particular declaration."""
    pattern = (r"^'" + re.escape(name) +
               r"' (does not depend on any axioms|depends on axioms:\s*\[([^\[\]]*)\])[ \t]*$")
    matches = list(re.finditer(pattern, text.replace("\r\n", "\n"), re.M))
    if len(matches) != 1:
        return None
    raw = matches[0].group(2)
    names = [] if raw is None else [s.strip() for s in raw.split(",")]
    if any(not re.fullmatch(r"[a-zA-Z0-9_'.]+", x) for x in names):
        return None
    return {"standard": [x for x in names if x in STANDARD],
            "sorryAx": [x for x in names if x == "sorryAx"],
            "custom_or_unknown": [x for x in names if x not in STANDARD | {"sorryAx"}]}


def binary():
    # Only use an installed Lean, never ask elan to provision one.
    candidates = [d for d in os.get_exec_path() if os.path.isabs(d)
                  and Path(d).resolve() != Path.cwd().resolve()]
    path = shutil.which("lean", path=os.pathsep.join(candidates)) if candidates else None
    if not path:
        return None
    p = Path(path)
    if (p.resolve().stem.lower() == "elan" or
            (p.parent.name == "bin" and p.parent.parent.name == ".elan") or
            (p.with_name("elan"+p.suffix).is_file() and p.samefile(p.with_name("elan"+p.suffix)))):
        return "shim"
    return str(p.resolve())


def run():
    report = empty()
    data = source()
    if not data or not report["statements"]:
        report["status"] = "source_mismatch"
        return report
    return _execute(report, data, "Examples.lean", NAMES)


def _execute(report, data, filename, names):
    """Private runner. Only called with our fixed file or compiled certificates."""
    if filename not in ("Examples.lean", "Certificate.lean") or len(data) > 24576 or not names:
        report["status"] = "source_mismatch"
        return report
    exe = binary()
    if exe in (None, "shim"):
        report["status"] = "missing" if exe is None else "shim"
        return report
    with tempfile.TemporaryDirectory(prefix="qtrail-lean-") as directory:
        Path(directory, filename).write_bytes(data)
        for arg, timeout in [("--version", 2), (filename, 5 if filename == "Examples.lean" else 10)]:
            row = {"command": "lean "+arg, "exit_code": None, "timeout_s": timeout,
                   "stdout": "", "stderr": ""}
            report["commands"].append(row)
            try:
                child = subprocess.run([exe, arg], cwd=directory, shell=False, check=False,
                                       stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout,
                                       env={"HOME": directory, "LANG": "C", "PATH": os.defpath})
                row["exit_code"] = child.returncode
                out, err = child.stdout, child.stderr
            except subprocess.TimeoutExpired as exc:
                out, err = exc.stdout or b"", exc.stderr or b""
                report["status"] = "timeout"
            except OSError:
                report["status"] = "failed"
                return report
            for stream, blob in (("stdout", out), ("stderr", err)):
                value = blob[:LIMIT].decode("utf-8", "replace")
                unsecret(value)
                row[stream] = value
            if report["status"] == "timeout":
                return report
            if max(len(out), len(err)) > LIMIT:
                report["status"] = "oversize"
                return report
            if row["exit_code"] != 0:
                report["status"] = "failed"
                return report
            if arg == "--version":
                report["version"] = row["stdout"].strip()
                if not re.match(r"^Lean \(version 4\.", report["version"]):
                    report["status"] = "unknown"
                    return report
    output = row["stdout"]
    deps = {n: classify(output, n) for n in names}
    report["dependencies"] = deps
    if any(x and (x["sorryAx"] or x["custom_or_unknown"]) for x in deps.values()):
        report["status"] = "untrusted"
    elif (not all(deps.values()) or row["stderr"].strip() or
          re.search(r"(?i)\b(sorry|sorryAx|admit|warning|error)\b", output)):
        report["status"] = "unknown"
    else:
        report["status"] = "checked"
    return report


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
