
import os
from dotenv import load_dotenv
from google import genai

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
model = os.getenv("GEMINI_MODEL")

print("Testing Gemini connection...")
print("Selected model:", model)

try:
    client = genai.Client(api_key=api_key)

    response = client.models.generate_content(
        model=model,
        contents="Reply with exactly: CloudEagle AI Builder is working!"
    )

    print("\nSUCCESS!")
    print(response.text)

except Exception as error:
    print("\nFAILED!")
    print(type(error).__name__)
    print(error)
