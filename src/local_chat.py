import os

from dotenv import load_dotenv
from openai import OpenAI


load_dotenv()

base_url = os.getenv("LMSTUDIO_BASE_URL")
model = os.getenv("LMSTUDIO_MODEL")
api_key = os.getenv("LMSTUDIO_API_KEY")

if not base_url or not model or not api_key:
    raise RuntimeError(
        "Set LMSTUDIO_BASE_URL, LMSTUDIO_MODEL, and LMSTUDIO_API_KEY in .env"
    )

client = OpenAI(
    base_url=base_url,
    api_key=api_key,
)

reply = client.chat.completions.create(
    model=model,
    messages=[
        {"role": "system", "content": "You are a concise local assistant."},
        {"role": "user", "content": "Reply with: Local model connection works."},
    ],
    temperature=0.2,
)

print(reply.choices[0].message.content)