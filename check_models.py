
import os
from dotenv import load_dotenv
from google import genai

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    print("ERROR: Gemini API key not found.")
    raise SystemExit(1)

client = genai.Client(api_key=api_key)

print("\nChecking available Gemini models...\n")

try:
    for model in client.models.list():
        actions = model.supported_actions or []

        if "generateContent" in actions:
            print("Model:", model.name)
            print("Supported:", actions)
            print("-" * 40)

except Exception as error:
    print("Could not retrieve models:")
    print(error)
