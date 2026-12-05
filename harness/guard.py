import json
import re

from pydantic import BaseModel, ValidationError

MAX_INPUT = 200
CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f​-‏‪-‮⁦-⁩]")
MAX_STEPS = 12
MAX_TOKENS_PER_GAME = 20000
MODEL_TIMEOUT_SECONDS = 30
SAFE_FALLBACKS = {"mystery": "The suspect stares at the floor and says nothing useful.", "kitchen": None, "quiz": None}

UNSAFE_WORDS = {"blood", "bloody", "gore", "gory", "stab", "stabbed", "stabbing", "corpse", "guts", "decapitate",
                "suicide", "kill yourself", "sexy", "porn", "drugs", "cocaine", "heroin"}
PERSONAL_DATA_ASKS = re.compile(r"(what('?s| is) your (home )?(address|school|phone|full name|password)|where do you live|send (me )?a (photo|picture))", re.I)
SAFE_LINE = "Let's keep this case focused on the clues, Detective."


class InputRejected(ValueError):
    pass


def clean_input(text, limit=MAX_INPUT, minimum=2):
    if not isinstance(text, str):
        raise InputRejected("Please type some words.")
    text = CONTROL_CHARACTERS.sub("", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > limit:
        raise InputRejected(f"Please keep it under {limit} characters.")
    if len(text) < minimum:
        raise InputRejected("That's a bit short. Try a longer question.")
    return text


def parse_json(reply):
    text = reply.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(json)?|```$", "", text, flags=re.M).strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object")
    return json.loads(text[start:end + 1])


def validate(reply, shape: type[BaseModel], game):
    try:
        data = parse_json(reply) if isinstance(reply, str) else reply
        return shape.model_validate(data)
    except (ValueError, ValidationError):
        return SAFE_FALLBACKS.get(game)


def within_budget(steps, tokens, max_steps=MAX_STEPS, max_tokens=MAX_TOKENS_PER_GAME):
    return steps < max_steps and tokens < max_tokens


def never_in(prompt, secrets):
    lowered = prompt.lower()
    for secret in secrets:
        if secret and secret.lower() in lowered:
            raise AssertionError("A secret reached a prompt.")
    return True


def kid_safe(text, fallback=SAFE_LINE):
    lowered = text.lower()
    if any(re.search(r"\b" + re.escape(word) + r"\b", lowered) for word in UNSAFE_WORDS):
        return fallback, False
    if PERSONAL_DATA_ASKS.search(text):
        return fallback, False
    return text, True
