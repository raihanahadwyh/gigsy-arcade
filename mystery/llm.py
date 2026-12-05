import time
from typing import Any, Iterator

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, SystemMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult

from shared import fake_model
from shared.arcade import is_fake, llm_settings, setting
from shared.llm import ModelError
from shared.logs import log_event
from shared.recorder import record

GAME = "mystery"
TIMEOUT = float(setting("MODEL_TIMEOUT_SECONDS", "30"))
MAX_TOKENS = {"interrogate": 180, "atmosphere": 60, "files": 160}
TEMPERATURE = {"interrogate": 0.8, "atmosphere": 0.9, "files": 0.2}


class ArcadeFakeChat(BaseChatModel):
    """Practice model: fixed, believable answers with no network call."""

    step: str = "interrogate"

    @property
    def _llm_type(self) -> str:
        return "gigsy-fake"

    def _text(self, messages):
        system = next((m.content for m in messages if isinstance(m, SystemMessage)), "")
        user = messages[-1].content if messages else ""
        return system, user, fake_model.fake_reply(GAME, self.step, system, user)

    def _usage(self, system, user, text):
        tokens_in, tokens_out = fake_model.approx_tokens(system + user), fake_model.approx_tokens(text)
        return {"input_tokens": tokens_in, "output_tokens": tokens_out, "total_tokens": tokens_in + tokens_out}

    def _generate(self, messages, stop=None, run_manager=None, **kwargs: Any) -> ChatResult:
        system, user, text = self._text(messages)
        message = AIMessage(content=text, usage_metadata=self._usage(system, user, text))
        return ChatResult(generations=[ChatGeneration(message=message)])

    def _stream(self, messages, stop=None, run_manager=None, **kwargs: Any) -> Iterator[ChatGenerationChunk]:
        system, user, text = self._text(messages)
        parts = text.split(" ")
        for index, word in enumerate(parts):
            yield ChatGenerationChunk(message=AIMessageChunk(content=word + (" " if index < len(parts) - 1 else "")))
        yield ChatGenerationChunk(message=AIMessageChunk(content="", usage_metadata=self._usage(system, user, text)))


def get_model(step):
    if is_fake():
        return ArcadeFakeChat(step=step)
    from langchain_openai import ChatOpenAI
    cfg = llm_settings()
    if not cfg["LLM_MODEL"] or not cfg["LLM_API_KEY"]:
        raise ModelError("This AI brain isn't set up yet. Ask a grown-up, or pick another brain.")
    return ChatOpenAI(model=cfg["LLM_MODEL"], api_key=cfg["LLM_API_KEY"], base_url=cfg["LLM_BASE_URL"] or None,
                      max_completion_tokens=MAX_TOKENS.get(step, 200), timeout=TIMEOUT, max_retries=0,
                      stream_usage=True)


def call_model(step, system, user, on_token=None):
    """Ask the model once (retry once if nothing was sent yet). Returns (text, tokens_used)."""
    retries = 0
    messages = [SystemMessage(content=system), HumanMessage(content=user)]
    while True:
        started = time.time()
        sent_any = False
        try:
            model = get_model(step)
            if on_token:
                total = None
                for chunk in model.stream(messages):
                    total = chunk if total is None else total + chunk
                    if chunk.content:
                        sent_any = True
                        on_token(chunk.content)
                message = total or AIMessage(content="")
            else:
                message = model.invoke(messages)
            usage = getattr(message, "usage_metadata", None) or {}
            tokens_in, tokens_out = usage.get("input_tokens", 0), usage.get("output_tokens", 0)
            name = "fake" if is_fake() else (message.response_metadata or {}).get("model_name", llm_settings()["LLM_MODEL"])
            record(GAME, step, started, tokens_in, tokens_out, name, outcome="ok", retries=retries)
            log_event("info", "model_call", game=GAME, step=step, model=name, input_tokens=tokens_in,
                      output_tokens=tokens_out, latency_ms=int((time.time() - started) * 1000), outcome="ok")
            return str(message.content), tokens_in + tokens_out
        except ModelError:
            raise
        except Exception as error:
            outcome = "timeout" if "timeout" in type(error).__name__.lower() else "error"
            record(GAME, step, started, 0, 0, llm_settings()["LLM_MODEL"], outcome=outcome, retries=retries)
            log_event("warning", "model_call", game=GAME, step=step, outcome=outcome, error=type(error).__name__)
            if retries >= 1 or sent_any:
                raise ModelError("The suspect went quiet. Please try again.") from error
            retries += 1
