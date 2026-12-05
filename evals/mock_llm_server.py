"""A stand-in OpenAI-compatible model server (like Ollama or LM Studio) for testing model switching without a key.

It answers /v1/chat/completions (streaming or not) with the practice model's replies and remembers which model name
each request asked for, so a check can prove every framework really called the brain the player chose.
"""
import json
import sys
import time
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shared.fake_model import approx_tokens, fake_reply  # noqa: E402

app = FastAPI()
LOG = []
STEPS = [
    ("Pantry Inspector", "kitchen", "inspect"), ("Head Chef", "kitchen", "chef"), ("Nutritionist", "kitchen", "nutrition"),
    ("Food Critic", "kitchen", "critic"), ("multiple-choice quiz question", "quiz", "writer"),
    ("Checker Chen", "quiz", "fact_checker"), ("Host Hana", "quiz", "host"), ("Intern Izzy", "quiz", "rookie"),
    ("Prof. Ong", "quiz", "professor"), ("Jester Jay", "quiz", "joker"), ("being questioned", "mystery", "interrogate"),
    ("sentence of atmosphere", "mystery", "atmosphere"), ("records clerk", "mystery", "files"),
]


def detect(system, user):
    for needle, game, step in STEPS:
        if needle in system:
            return game, step
    return "unknown", "unknown"


@app.get("/v1/models")
def list_models():
    return {"object": "list", "data": [{"id": "mock-home-llama", "object": "model"}, {"id": "mock-spark", "object": "model"}]}


@app.get("/_log")
def show_log():
    return LOG


@app.post("/v1/chat/completions")
async def chat(request: Request):
    body = await request.json()
    messages = body.get("messages", [])
    system = "\n".join(str(m.get("content", "")) for m in messages if m.get("role") == "system")
    user = "\n".join(str(m.get("content", "")) for m in messages if m.get("role") != "system")
    game, step = detect(system, user)
    text = fake_reply(game, step, system, user)
    if game == "kitchen" and "Final Answer" not in text:
        text = "Thought: I now can give a great answer\nFinal Answer: " + text
    LOG.append({"model": body.get("model"), "game": game, "step": step, "stream": bool(body.get("stream")),
                "auth": bool(request.headers.get("authorization"))})
    usage = {"prompt_tokens": approx_tokens(system + user), "completion_tokens": approx_tokens(text)}
    usage["total_tokens"] = usage["prompt_tokens"] + usage["completion_tokens"]
    base = {"id": "mock-1", "created": int(time.time()), "model": body.get("model")}
    if body.get("stream"):
        def events():
            words = text.split(" ")
            for i, word in enumerate(words):
                chunk = dict(base, object="chat.completion.chunk",
                             choices=[{"index": 0, "delta": {"content": word + (" " if i < len(words) - 1 else "")}, "finish_reason": None}])
                yield f"data: {json.dumps(chunk)}\n\n"
            yield f"data: {json.dumps(dict(base, object='chat.completion.chunk', choices=[{'index': 0, 'delta': {}, 'finish_reason': 'stop'}]))}\n\n"
            yield f"data: {json.dumps(dict(base, object='chat.completion.chunk', choices=[], usage=usage))}\n\n"
            yield "data: [DONE]\n\n"
        return StreamingResponse(events(), media_type="text/event-stream")
    return JSONResponse(dict(base, object="chat.completion", usage=usage,
                             choices=[{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "stop"}]))
