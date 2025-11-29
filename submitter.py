import json
from typing import Any, Dict

import aiohttp


async def submit_answer(url: str, payload: Dict[str, Any], timeout: int = 40) -> Dict[str, Any]:
    """
    POST the answer payload to the given submit URL and return parsed JSON.
    Raises RuntimeError if response is not JSON.
    """
    async with aiohttp.ClientSession() as session:
        async with session.post(url, json=payload, timeout=timeout) as resp:
            text = await resp.text()
            try:
                data = json.loads(text)
            except json.JSONDecodeError:
                raise RuntimeError(f"Non-JSON response from submit URL: {text[:200]}")
            return data
