
"""Safe validation workflow for generated integrations."""

import ast
import importlib.util
from pathlib import Path

from core.security_checker import check_file


def run_sandbox(file_path: str) -> dict:
    """Validate generated code without executing it."""

    path = Path(file_path)

    results = {
        "file": str(path),
        "syntax": "NOT_RUN",
        "security": "NOT_RUN",
        "dependencies": "NOT_RUN",
        "passed": False,
        "details": [],
    }

    if not path.exists():
        results["details"].append("Generated file not found.")
        return results

    code = path.read_text(encoding="utf-8")

    # 1. Python syntax validation
    try:
        ast.parse(code)
        results["syntax"] = "PASSED"
    except SyntaxError as error:
        results["syntax"] = "FAILED"
        results["details"].append(str(error))
        return results

    # 2. Security validation
    security = check_file(str(path))

    results["security"] = (
        "PASSED" if security["passed"] else "FAILED"
    )

    results["details"].extend(security["issues"])
    results["details"].extend(security["warnings"])

    # 3. Dependency availability check
    required_packages = ["requests", "dotenv", "google.genai"]

    missing = []

    for package in required_packages:
        if importlib.util.find_spec(package) is None:
            missing.append(package)

    if missing:
        results["dependencies"] = "FAILED"
        results["details"].append(
            "Missing dependencies: " + ", ".join(missing)
        )
    else:
        results["dependencies"] = "PASSED"

    # Final result
    results["passed"] = (
        results["syntax"] == "PASSED"
        and results["security"] == "PASSED"
        and results["dependencies"] == "PASSED"
    )

    results["details"].append(
        "Validation-only sandbox: generated code was not executed."
    )

    return results
