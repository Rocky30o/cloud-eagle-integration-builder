
import json

from core.sandbox import run_sandbox

print("Starting sandbox validation...\n")

result = run_sandbox(
    "generated/calendly_integration.py"
)

print(json.dumps(result, indent=2))

with open(
    "generated/sandbox_report.json",
    "w",
    encoding="utf-8"
) as file:
    json.dump(result, file, indent=2)

print("\nSandbox report saved successfully.")
