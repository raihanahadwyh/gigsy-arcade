import time

from shared import fake_model
from shared.arcade import is_fake, llm_settings, setting
from shared.logs import log_event
from shared.recorder import record

MODEL_TIMEOUT_SECONDS = float(setting("MODEL_TIMEOUT_SECONDS", "30"))
MAX_RETRIES = 1
_NO_TEMPERATURE = {"value": False}


class ModelError(RuntimeError):
    pass


def _client():
    from openai import OpenAI
    cfg = llm_settings()
    return OpenAI(api_key=cfg["LLM_API_KEY"], base_url=cfg["LLM_BASE_URL"] or None, timeout=MODEL_TIMEOUT_SECONDS)


def _real_call(system, user, json_mode, max_tokens, temperature):
    cfg = llm_settings()
    kwargs = {
        "model": cfg["LLM_MODEL"],
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "max_completion_tokens": max_tokens,
    }
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    if temperature is not None and not _NO_TEMPERATURE["value"]:
        kwargs["temperature"] = temperature
    client = _client()
    try:
        response = client.chat.completions.create(**kwargs)
    except Exception as error:
        if "temperature" in str(error).lower() and "temperature" in kwargs:
            _NO_TEMPERATURE["value"] = True
            kwargs.pop("temperature")
            response = client.chat.completions.create(**kwargs)
        else:
            raise
    usage = response.usage
    text = response.choices[0].message.content or ""
    return text, usage.prompt_tokens if usage else 0, usage.completion_tokens if usage else 0, response.model


def complete(game, step, system, user, json_mode=False, max_tokens=400, temperature=None):
    cfg = llm_settings()
    if not is_fake() and (not cfg["LLM_MODEL"] or not cfg["LLM_API_KEY"]):
        raise ModelError("This AI brain isn't set up yet. Ask a grown-up, or pick another brain.")
    retries = 0
    while True:
        started = time.time()
        try:
            if is_fake():
                text = fake_model.fake_reply(game, step, system, user)
                tokens_in, tokens_out, model = fake_model.approx_tokens(system + user), fake_model.approx_tokens(text), "fake"
            else:
                text, tokens_in, tokens_out, model = _real_call(system, user, json_mode, max_tokens, temperature)
            record(game, step, started, tokens_in, tokens_out, model, outcome="ok", retries=retries)
            log_event("info", "model_call", game=game, step=step, model=model, input_tokens=tokens_in,
                      output_tokens=tokens_out, latency_ms=int((time.time() - started) * 1000), outcome="ok")
            return text
        except Exception as error:
            outcome = "timeout" if "timeout" in type(error).__name__.lower() else "error"
            record(game, step, started, 0, 0, llm_settings()["LLM_MODEL"], outcome=outcome, retries=retries)
            log_event("warning", "model_call", game=game, step=step, outcome=outcome, error=type(error).__name__)
            if retries >= MAX_RETRIES:
                raise ModelError("The model did not answer. Please try again.") from error
            retries += 1
