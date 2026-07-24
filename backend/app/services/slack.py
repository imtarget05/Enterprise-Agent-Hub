import os
from typing import Optional

import httpx
from dotenv import load_dotenv

load_dotenv()

SLACK_BOT_TOKEN = os.getenv("SLACK_BOT_TOKEN", "")
SLACK_API_BASE = "https://slack.com/api"


async def send_message(
    channel: str,
    text: str,
    thread_ts: Optional[str] = None,
    blocks: Optional[list] = None,
) -> dict:
    if not SLACK_BOT_TOKEN:
        raise ValueError("SLACK_BOT_TOKEN is not configured")
    url = f"{SLACK_API_BASE}/chat.postMessage"
    headers = {
        "Authorization": f"Bearer {SLACK_BOT_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {"channel": channel, "text": text}
    if thread_ts:
        payload["thread_ts"] = thread_ts
    if blocks:
        payload["blocks"] = blocks
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        return resp.json()


async def send_dm(
    user_id: str,
    text: str,
    thread_ts: Optional[str] = None,
) -> dict:
    if not SLACK_BOT_TOKEN:
        raise ValueError("SLACK_BOT_TOKEN is not configured")
    url = f"{SLACK_API_BASE}/chat.postMessage"
    headers = {
        "Authorization": f"Bearer {SLACK_BOT_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {"channel": user_id, "text": text}
    if thread_ts:
        payload["thread_ts"] = thread_ts
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        return resp.json()


async def get_user_info(user_id: str) -> dict:
    if not SLACK_BOT_TOKEN:
        raise ValueError("SLACK_BOT_TOKEN is not configured")
    url = f"{SLACK_API_BASE}/users.info"
    headers = {"Authorization": f"Bearer {SLACK_BOT_TOKEN}"}
    params = {"user": user_id}
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(url, params=params, headers=headers)
        resp.raise_for_status()
        return resp.json()


async def list_channels(limit: int = 100) -> dict:
    if not SLACK_BOT_TOKEN:
        raise ValueError("SLACK_BOT_TOKEN is not configured")
    url = f"{SLACK_API_BASE}/conversations.list"
    headers = {"Authorization": f"Bearer {SLACK_BOT_TOKEN}"}
    params = {"limit": limit, "types": "public_channel,private_channel"}
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(url, params=params, headers=headers)
        resp.raise_for_status()
        return resp.json()


async def verify_slack_signature(
    signing_secret: str,
    timestamp: str,
    body: str,
    signature: str,
) -> bool:
    import hashlib
    import hmac
    base_string = f"v0:{timestamp}:{body}"
    computed = (
        "v0="
        + hmac.new(
            signing_secret.encode(),
            base_string.encode(),
            hashlib.sha256,
        ).hexdigest()
    )
    return hmac.compare_digest(computed, signature)
