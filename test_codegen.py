
import ast
import json
import os

from core.code_generator import generate_integration, save_integration

REQUIREMENTS = (
    "Retrieve organization information, organization memberships "
    "and scheduled events from Calendly."
)

print("Loading API analysis...")

analysis_path = "generated/analysis.json"

if not os.path.exists(analysis_path):
    raise FileNotFoundError(
        "Analysis file not found. Run test_analyzer.py first."
    )

with open(analysis_path, "r", encoding="utf-8") as file:
    analysis = json.load(file)

print("Analysis loaded successfully.")

print("\nAsking Gemini to generate integration code...")

code = generate_integration(analysis, REQUIREMENTS)

print("\nChecking Python syntax...")

try:
    ast.parse(code)
    print("Python syntax validation: PASSED")
except SyntaxError as error:
    raise RuntimeError(
        f"Generated code contains a syntax error: {error}"
    ) from error

output_path = save_integration(code)

print("\nIntegration generated successfully!")
print("Saved to:", output_path)

print("\nGenerated code preview:\n")
print(code[:3000])
