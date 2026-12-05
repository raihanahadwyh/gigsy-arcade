import os

os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("OTEL_SDK_DISABLED", "true")
os.environ.setdefault("CREWAI_TRACING_ENABLED", "false")

from crewai.llms.base_llm import BaseLLM  # noqa: E402

from shared.arcade import is_fake, llm_settings  # noqa: E402
from shared.llm import complete  # noqa: E402

STEP_BY_ROLE = {"Pantry Inspector": "inspect", "Head Chef": "chef", "Nutritionist": "nutrition", "Food Critic": "critic"}
MAX_TOKENS = {"inspect": 300, "chef": 700, "nutrition": 250, "critic": 250}
TEMPERATURE = {"inspect": 0.0, "chef": 0.7, "nutrition": 0.2, "critic": 0.3}


class ArcadeLLM(BaseLLM):
    """One model adapter for every kitchen agent: the practice model or the real one, always recorded."""

    def call(self, messages, tools=None, callbacks=None, available_functions=None, from_task=None, from_agent=None,
             response_model=None):
        if isinstance(messages, str):
            messages = [{"role": "user", "content": messages}]
        system = "\n".join(str(m.get("content", "")) for m in messages if m.get("role") == "system")
        user = "\n".join(str(m.get("content", "")) for m in messages if m.get("role") != "system")
        step = STEP_BY_ROLE.get(getattr(from_agent, "role", ""), "chef")
        text = complete("kitchen", step, system, user, max_tokens=MAX_TOKENS[step], temperature=TEMPERATURE[step])
        if is_fake() and "Final Answer" not in text:
            text = "Thought: I now can give a great answer\nFinal Answer: " + text
        return text

    def supports_function_calling(self):
        return False

    def supports_stop_words(self):
        return False

    def get_context_window_size(self):
        return 128000


def get_llm():
    return ArcadeLLM(model=llm_settings()["LLM_MODEL"] or "fake")
