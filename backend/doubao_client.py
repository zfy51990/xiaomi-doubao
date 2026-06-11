"""
豆包大模型 API 客户端 (火山引擎 Ark Responses API)
====================================================
使用 /api/v3/responses 端点，直接用模型名，无需创建推理接入点。
支持多轮对话 + 启动预热。
"""

import asyncio
import json
import logging
import time
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

ARK_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"

MODELS = {
    "doubao-pro-2":   "doubao-seed-2-0-pro-260215",
    "doubao-lite-2":  "doubao-seed-2-0-lite-260428",
    "doubao-mini-2":  "doubao-seed-2-0-mini-260428",
    "doubao-pro-16":  "doubao-seed-1-6-250615",
    "doubao-flash-16":"doubao-seed-1-6-flash-250615",
    "deepseek-v3":    "deepseek-v3-2-251201",
}

# 语音场景优化提示词：短、口语化、适合播报
DEFAULT_SYSTEM_PROMPT = (
    "你是豆包，字节跳动的AI助手，现在运行在小米音箱上。"
    "用口语化短句回答，每次2-3句话，像朋友聊天。"
    "不要说「作为AI」之类的套话。直接给答案。"
)


class DoubaoClient:
    """豆包大模型 API 客户端（Responses API）"""

    def __init__(
        self,
        api_key: str,
        model: str = "doubao-lite-2",
        base_url: str = ARK_BASE_URL,
        timeout: float = 30.0,
        max_retries: int = 2,
    ):
        self.api_key = api_key
        self.model = MODELS.get(model, model)
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
        self._last_response_id: Optional[str] = None

    def warmup(self) -> bool:
        """启动预热：发一个简单请求唤醒模型缓存，减少首次对话延迟"""
        try:
            logger.info("🔥 预热豆包模型...")
            result = asyncio.run(self._chat_async(
                [{"role": "user", "content": "嗯"}],
                temperature=0.6, max_tokens=10, system_prompt=None,
            ))
            logger.info("✅ 预热完成")
            return True
        except Exception as e:
            logger.warning("⚠️ 预热未完成（不影响使用）: %s", e)
            return False

    def chat(
        self,
        messages: list[dict],
        temperature: float = 0.6,
        max_tokens: int = 256,
        system_prompt: Optional[str] = None,
    ) -> str:
        """同步对话（语音优化默认参数：低温度、短输出）"""
        return asyncio.run(self._chat_async(messages, temperature, max_tokens, system_prompt))

    async def chat_async(
        self,
        messages: list[dict],
        temperature: float = 0.6,
        max_tokens: int = 256,
        system_prompt: Optional[str] = None,
    ) -> str:
        return await self._chat_async(messages, temperature, max_tokens, system_prompt)

    async def _chat_async(
        self,
        messages: list[dict],
        temperature: float,
        max_tokens: int,
        system_prompt: Optional[str],
    ) -> str:
        input_items = []
        if system_prompt:
            input_items.append({
                "role": "developer",
                "content": [{"type": "input_text", "text": system_prompt}],
            })
        for msg in messages:
            input_items.append({
                "role": msg["role"],
                "content": [{"type": "input_text", "text": msg["content"]}],
            })

        payload = {
            "model": self.model,
            "input": input_items,
            "max_output_tokens": max_tokens,
        }
        if self._last_response_id:
            payload["previous_response_id"] = self._last_response_id

        last_error = None
        for attempt in range(self.max_retries + 1):
            try:
                async with httpx.AsyncClient(
                    base_url=self.base_url,
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    timeout=self.timeout,
                ) as client:
                    resp = await client.post("/responses", json=payload)
                    resp.raise_for_status()
                    data = resp.json()
                    self._last_response_id = data.get("id")

                    reply = ""
                    for item in data.get("output", []):
                        if item.get("type") == "message":
                            for c in item.get("content", []):
                                if c.get("type") == "output_text":
                                    reply += c.get("text", "")
                    return reply.strip()

            except httpx.HTTPStatusError as e:
                last_error = e
                logger.warning("HTTP error (attempt %d/%d): %s", attempt + 1, self.max_retries + 1, e)
                if attempt < self.max_retries:
                    await asyncio.sleep(1.0 * (attempt + 1))
            except (httpx.RequestError, httpx.TimeoutException) as e:
                last_error = e
                logger.warning("Request error (attempt %d/%d): %s", attempt + 1, self.max_retries + 1, e)
                if attempt < self.max_retries:
                    await asyncio.sleep(1.0 * (attempt + 1))

        raise RuntimeError(f"豆包 API 调用失败: {last_error}")
