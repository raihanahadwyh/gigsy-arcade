import asyncio
from typing import AsyncGenerator

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.genai import types

from shared.arcade import llm_settings
from shared.llm import complete

MAX_TOKENS = {"writer": 300, "fact_checker": 120, "host": 80, "rookie": 80, "professor": 80, "joker": 80}


def _text(content):
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    parts = getattr(content, "parts", None) or []
    return "\n".join(p.text for p in parts if getattr(p, "text", None))


class ArcadeAdkLlm(BaseLlm):
    """ADK model adapter: the practice model or the real model, one recorded call per agent turn."""

    step: str = "writer"

    async def generate_content_async(self, llm_request, stream: bool = False) -> AsyncGenerator[LlmResponse, None]:
        config = llm_request.config
        system = _text(getattr(config, "system_instruction", None)) if config else ""
        user = "\n".join(_text(c) for c in llm_request.contents or [])
        temperature = getattr(config, "temperature", None) if config else None
        text = await asyncio.to_thread(complete, "quiz", self.step, system, user, True, MAX_TOKENS.get(self.step, 120),
                                       temperature)
        yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text=text)]))


def get_model(step):
    return ArcadeAdkLlm(model=llm_settings()["LLM_MODEL"] or "fake", step=step)
