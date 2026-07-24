import json
import os
from typing import AsyncGenerator, Optional

import httpx
from dotenv import load_dotenv

load_dotenv()

LLM_ENDPOINT = os.getenv("LLM_ENDPOINT", "http://localhost:8000/v1")
LLM_API_KEY = os.getenv("LLM_API_KEY", "sk-no-key-required")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen2.5:7b")
LLM_TIMEOUT = int(os.getenv("LLM_TIMEOUT", "120"))


HEADERS = {
    "Authorization": f"Bearer {LLM_API_KEY}",
    "Content-Type": "application/json",
}


async def chat_completion(
    messages: list[dict],
    model: Optional[str] = None,
    temperature: float = 0.7,
    max_tokens: int = 2048,
    stream: bool = False,
) -> dict:
    url = f"{LLM_ENDPOINT}/chat/completions"
    payload = {
        "model": model or LLM_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": stream,
    }
    async with httpx.AsyncClient(timeout=LLM_TIMEOUT) as client:
        resp = await client.post(url, json=payload, headers=HEADERS)
        resp.raise_for_status()
        return resp.json()


async def chat_completion_stream(
    messages: list[dict],
    model: Optional[str] = None,
    temperature: float = 0.7,
    max_tokens: int = 2048,
) -> AsyncGenerator[str, None]:
    url = f"{LLM_ENDPOINT}/chat/completions"
    payload = {
        "model": model or LLM_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": True,
    }
    async with httpx.AsyncClient(timeout=LLM_TIMEOUT) as client:
        async with client.stream("POST", url, json=payload, headers=HEADERS) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if line.startswith("data: "):
                    data_str = line[6:]
                    if data_str.strip() == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)
                        delta = chunk.get("choices", [{}])[0].get("delta", {})
                        content = delta.get("content", "")
                        if content:
                            yield content
                    except json.JSONDecodeError:
                        continue


async def classify_intent(
    text: str,
    candidate_intents: Optional[list[str]] = None,
) -> str:
    if candidate_intents is None:
        candidate_intents = [
            "query_knowledge",
            "execute_agent",
            "crud_sheet",
            "get_analytics",
            "greeting",
            "unknown",
        ]
    intent_list = "\n".join(f"- {i}" for i in candidate_intents)
    system_prompt = (
        "You are an intent classifier. Given a user message, respond with exactly "
        "one intent label from the list below. Do not include any other text.\n\n"
        f"Available intents:\n{intent_list}"
    )
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": text},
    ]
    result = await chat_completion(messages, temperature=0.1, max_tokens=50)
    content = result.get("choices", [{}])[0].get("message", {}).get("content", "unknown")
    return content.strip().lower()
