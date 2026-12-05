import random
import re

ROUNDS = 5
ANSWER_SECONDS = 30
GRACE_SECONDS = 2
POINTS = 10
QUESTION_TRIES = 3
TOPIC_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9 &'\-]{1,39}")
TOPICS = ["Science", "Maths", "Geography", "Animals and Nature", "Space", "Human Body and Health",
          "Malaysia and the World", "General Knowledge"]
PLAYERS = ["player", "rookie", "professor", "joker"]


class BadMove(ValueError):
    pass


def clean_topic(topic):
    text = re.sub(r"\s+", " ", (topic or "General Knowledge").strip())
    if not TOPIC_PATTERN.fullmatch(text):
        raise BadMove("Pick an episode topic from the tape rack.")
    match = next((t for t in TOPICS if t.lower() == text.lower()), None)
    if not match:
        raise BadMove("Pick an episode topic from the tape rack.")
    return match


def shuffled(question, rng=random):
    order = list(range(4))
    rng.shuffle(order)
    options = [question["options"][i] for i in order]
    return {"question": question["question"], "options": options, "correct": order.index(question["correct"])}


def in_time(asked_at, now):
    return 0 <= now - asked_at <= ANSWER_SECONDS + GRACE_SECONDS


def score(scores, correct, choices):
    new = dict(scores)
    for name, choice in choices.items():
        if choice is not None and choice == correct:
            new[name] = new.get(name, 0) + POINTS
    return new
