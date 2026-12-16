"""Quick command-line test for the fetcher and analyzer."""
import json
import os
import sys

from core.analyzer import analyze_docs
from core.doc_fetcher import fetch_docs, load_docs_from_file

URL = "https://developer.calendly.com/api-docs/4b402d5ab3edd-calendly-developer"
REQUIREMENTS = "Retrieve the users in my organization and basic activity/usage data such as scheduled events."

if len(sys.argv) > 1:
    print(f"Reading docs from file: {sys.argv[1]}")
    result = load_docs_from_file(sys.argv[1])
else:
    print(f"Fetching docs from: {URL}")
    result = fetch_docs(URL)

print(f"Characters fetched: {len(result['text'])}")
if result["warning"]:
    print("WARNING:", result["warning"])
if not result["ok"]:
    sys.exit("Stopping: no usable documentation text.")

print("Asking Gemini to analyse... (10-30 seconds)")
analysis = analyze_docs(result["text"], REQUIREMENTS)
os.makedirs("generated", exist_ok=True)
with open("generated/analysis.json", "w", encoding="utf-8") as f:
    json.dump(analysis, f, indent=2)
print(json.dumps(analysis, indent=2))
print("\nSaved to generated/analysis.json")