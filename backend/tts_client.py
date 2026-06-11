"""
火山引擎语音合成 (TTS) 客户端
===============================
将文本转为自然语音，支持多种豆包音色，输出 MP3/WAV 音频。
"""

import asyncio
import hashlib
import hmac
import json
import logging
import os
import time
import uuid
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

# 火山引擎 TTS 端点
TTS_BASE_URL = "https://openspeech.bytedance.com/api/v1/tts"

# 豆包推荐音色
VOICES = {
    "doubao_woman": "BV700_streaming",   # 豆包女声（推荐）
    "doubao_man":   "BV701_streaming",   # 豆包男声
    "zh_woman":     "BV001_streaming",   # 通用女声
    "zh_man":       "BV002_streaming",   # 通用男声
}


class TTSClient:
    """火山引擎 TTS 客户端"""

    def __init__(
        self,
        app_id: str,
        access_token: str,
        voice: str = "doubao_woman",
        base_url: str = TTS_BASE_URL,
        timeout: float = 30.0,
    ):
        self.app_id = app_id
        self.access_token = access_token
        self.voice = VOICES.get(voice, voice)
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    # ---- 同步接口 ----

    def synthesize(self, text: str, output_path: Optional[str] = None) -> bytes:
        """
        将文本合成为语音，返回音频字节。

        Args:
            text: 要合成的文本（建议 200 字以内）
            output_path: 可选，保存到文件

        Returns:
            bytes: MP3 音频数据
        """
        return asyncio.run(self._synthesize_async(text, output_path))

    # ---- 异步实现 ----

    async def synthesize_async(self, text: str, output_path: Optional[str] = None) -> bytes:
        return await self._synthesize_async(text, output_path)

    async def _synthesize_async(self, text: str, output_path: Optional[str]) -> bytes:
        if not text.strip():
            raise ValueError("合成文本不能为空")

        # 截断过长文本（TTS 单次限制约 200 字）
        max_chars = 200
        if len(text) > max_chars:
            text = text[:max_chars - 3] + "..."

        payload = {
            "app": {"appid": self.app_id, "token": self.access_token, "cluster": "volcano_tts"},
            "user": {"uid": "xiaomi_doubao_user"},
            "audio": {
                "voice_type": self.voice,
                "encoding": "mp3",
                "speed_ratio": 1.0,
                "volume_ratio": 1.0,
                "pitch_ratio": 1.0,
            },
            "request": {
                "reqid": str(uuid.uuid4()),
                "text": text,
                "text_type": "plain",
                "operation": "query",
                "with_frontend": 1,
                "frontend_type": "unitTson",
            },
        }

        headers = {
            "Authorization": f"Bearer;{self.access_token}",
            "Content-Type": "application/json",
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(self.base_url, json=payload, headers=headers)
            resp.raise_for_status()

            result = resp.json()
            code = result.get("code", -1)

            if code != 3000:  # 3000 = 成功
                msg = result.get("message", "未知错误")
                raise RuntimeError(f"TTS 合成失败 (code={code}): {msg}")

            audio_b64 = result.get("data", "")
            if not audio_b64:
                raise RuntimeError("TTS 返回了空的音频数据")

            import base64
            audio_bytes = base64.b64decode(audio_b64)

            if output_path:
                os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
                with open(output_path, "wb") as f:
                    f.write(audio_bytes)
                logger.info("音频已保存: %s (%d bytes)", output_path, len(audio_bytes))

            return audio_bytes
