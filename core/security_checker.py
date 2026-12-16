
"""Basic static security checks for AI-generated integration code."""

import ast
import re
from pathlib import Path


DANGEROUS_CALLS = {
    "eval",
    "exec",
    "compile",
    "__import__",
}

SECRET_PATTERNS = [
    r"(?i)(api[_-]?key|secret|password|access[_-]?token)\s*=\s*['\"][^'\"]{8,}['\"]",
    r"(?i)Bearer\s+[A-Za-z0-9._~+/=-]{20,}",
]


def check_security(code: str) -> dict:
    """Inspect generated Python code without executing it."""

    issues = []
    warnings = []

    try:
        tree = ast.parse(code)
    except SyntaxError as error:
        return {
            "passed": False,
            "issues": [f"Python syntax error: {error}"],
            "warnings": [],
        }

    # Check for dangerous function calls and operations.
    for node in ast.walk(tree):

        if isinstance(node, ast.Call):

            if isinstance(node.func, ast.Name):
                if node.func.id in DANGEROUS_CALLS:
                    issues.append(
                        f"Dangerous function detected: {node.func.id}"
                    )

            if isinstance(node.func, ast.Attribute):
                if node.func.attr in ("system", "popen"):
                    issues.append(
                        f"Potentially unsafe system operation: {node.func.attr}"
                    )

        # Check for suspicious hardcoded credentials.
        if isinstance(node, ast.Constant) and isinstance(node.value, str):

            value = node.value

            for pattern in SECRET_PATTERNS:
                if re.search(pattern, value):
                    issues.append("Possible hardcoded credential detected.")
                    break

    # Check that credentials are read from environment variables.
    if "os.getenv" not in code and "os.environ" not in code:
        warnings.append(
            "No environment-based credential loading detected."
        )

    # Check that HTTP requests use timeouts.
    if "requests" in code and "timeout=" not in code:
        warnings.append(
            "HTTP requests may be missing timeout protection."
        )

    # Check for possible token exposure in logs.
    if re.search(r"logger\.(info|debug|warning).*token", code, re.I):
        issues.append(
            "Possible credential exposure through application logs."
        )

    return {
        "passed": len(issues) == 0,
        "issues": issues,
        "warnings": warnings,
    }


def check_file(path: str) -> dict:
    """Run security checks on a Python file."""

    code = Path(path).read_text(encoding="utf-8")
    return check_security(code)
