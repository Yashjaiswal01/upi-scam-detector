"""Finds out why Gemini isn't answering. Never prints your key."""
import os
import sys

MODELS = ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
MEANING = {
    400: "Google rejected the request or the key. Create a new key and set it again.",
    401: "The key is wrong. Create a new key and set it again.",
    403: "This key isn't allowed to use Gemini. Create a new key in Google AI Studio.",
    404: "This model isn't available to you.",
    429: "Free limit reached for this model.",
    500: "Google has a problem right now. Try again later.",
    503: "This model is busy right now.",
    504: "This model took too long to answer.",
}

key = os.environ.get("GEMINI_API_KEY", "")
if not key.strip():
    sys.exit('RESULT: No key is set in this window. Run: $env:GEMINI_API_KEY="your key"')
if key != key.strip() or " " in key or '"' in key:
    sys.exit("RESULT: Your key has a space or a quote mark in it. Set it again carefully.")
print(f"Key is set ({len(key)} characters).")

try:
    from google import genai
    from google.genai import types
except ImportError:
    sys.exit("RESULT: The Gemini package is missing. Run: python -m pip install -r agent/requirements.txt")

client = genai.Client(api_key=key, http_options=types.HttpOptions(retry_options=types.HttpRetryOptions(attempts=1)))
for model in MODELS:
    print(f"Trying {model} (up to 40 seconds)...", flush=True)
    try:
        client.interactions.create(model=model, input="Say hello", store=False, timeout=40)
    except Exception as e:
        code = getattr(e, "status_code", None)
        detail = " ".join(str(e).replace(key, "[key hidden]").split())[:300]
        print(f"  Failed: {MEANING.get(code, 'No answer from Google.')}\n  Details: {type(e).__name__}: {detail}")
        if code in (401, 403):
            break
        continue
    print(f"  Works!\n\nRESULT: {model} works. Now run these two lines:\n")
    print(f'$env:GEMINI_MODEL="{model}"')
    print('python -m agent "Your SBI KYC expired. Update at http://sbi-kyc.example"')
    break
else:
    print("\nRESULT: No model answered. Send a screenshot of everything above.")
