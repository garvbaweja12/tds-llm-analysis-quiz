import os
from google import genai
from load_env import load_env

load_env()

api_key = os.getenv("GEMINI_API_KEY")
print("Loaded key:", api_key)

client = genai.Client(api_key=api_key)

response = client.models.generate_content(
    model="gemini-2.5-flash",
    contents="Say one short line about AI."
)

print("\nMODEL RESPONSE:")
print(response.text)
