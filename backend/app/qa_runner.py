from __future__ import annotations

import asyncio
import json
import os
import sys
from dataclasses import dataclass
from typing import List, Optional, Dict, Tuple

TEST_PATTERNS = ("test_", "_test.py")


@dataclass
class RunnerResult:
    runner: str  # e.g., "pytest" or "npm"
    passed: bool
    output: str
    details: Dict[str, str]


def _has_py_tests(root: str) -> bool:
    for dirpath, _, filenames in os.walk(root):
        for fn in filenames:
            if fn.endswith(".py") and (fn.startswith("test_") or fn.endswith("_test.py")):
                return True
    return False


def _find_package_json(root: str) -> Optional[str]:
    for dirpath, _, filenames in os.walk(root):
        if "package.json" in filenames:
            return dirpath
    return None


async def _run_subprocess(cmd: List[str], cwd: str, timeout_sec: int) -> Tuple[int, str]:
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        cwd=cwd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )
    try:
        out, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout_sec)
    except asyncio.TimeoutError:
        proc.kill()
        raise TimeoutError(f"Command timed out after {timeout_sec}s: {' '.join(cmd)}")
    rc = proc.returncode
    output = out.decode("utf-8", errors="replace") if out else ""
    return rc, output


async def run_pytest(root: str, timeout_sec: int = 60) -> Optional[RunnerResult]:
    """
    Discover and run pytest tests under 'root'. Returns None if no tests are present.
    Uses `python -m pytest -q --maxfail=1`.
    """
    if not _has_py_tests(root):
        return None

    cmd = [sys.executable, "-m", "pytest", "-q", "--maxfail=1", "--disable-warnings"]
    try:
        rc, output = await _run_subprocess(cmd, cwd=root, timeout_sec=timeout_sec)
        passed = (rc == 0)
        details = {
            "failures": "0" if passed else "1",
            "skipped": str(output.count(" SKIPPED ")),
        }
        return RunnerResult(runner="pytest", passed=passed, output=output, details=details)
    except Exception as e:
        return RunnerResult(runner="pytest", passed=False, output=str(e), details={"errors": "1"})


async def run_npm_test(root: str, timeout_sec: int = 90) -> Optional[RunnerResult]:
    """
    If a package.json is found under root, run `npm test` in that directory.
    Returns None if no package.json found.
    """
    pkg_dir = _find_package_json(root)
    if not pkg_dir:
        return None

    # Prefer npm; fall back to npx if unavailable
    cmd = ["npm", "test", "--silent"]
    try:
        rc, output = await _run_subprocess(cmd, cwd=pkg_dir, timeout_sec=timeout_sec)
        passed = (rc == 0)
        details = {"package_dir": pkg_dir}
        return RunnerResult(runner="npm", passed=passed, output=output, details=details)
    except Exception as e:
        # Try npx as a fallback
        try:
            rc, output = await _run_subprocess(["npx", "-y", "npm", "test", "--silent"], cwd=pkg_dir, timeout_sec=timeout_sec)
            passed = (rc == 0)
            details = {"package_dir": pkg_dir}
            return RunnerResult(runner="npm", passed=passed, output=output, details=details)
        except Exception as e2:
            return RunnerResult(runner="npm", passed=False, output=f"{e}\n{e2}", details={"package_dir": pkg_dir, "errors": "1"})


async def run_all_tests(root: str, timeout_sec_py: int = 60, timeout_sec_node: int = 90) -> List[RunnerResult]:
    results: List[RunnerResult] = []
    py = await run_pytest(root, timeout_sec=timeout_sec_py)
    if py is not None:
        results.append(py)
    npm = await run_npm_test(root, timeout_sec=timeout_sec_node)
    if npm is not None:
        results.append(npm)
    return results
