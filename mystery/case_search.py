import math
import re
from collections import Counter
from pathlib import Path

FILES = Path(__file__).parent / "data" / "case_files"
STOP = {"the", "a", "an", "and", "or", "of", "to", "in", "on", "at", "is", "was", "were", "who", "what", "when",
        "where", "why", "how", "did", "do", "does", "for", "with", "by", "it", "he", "she", "they", "his", "her",
        "i", "you", "me", "about", "tell", "any", "there", "this", "that", "be", "from", "mr", "has", "have"}
MIN_SCORE = 1.0


def words(text):
    return [w for w in re.findall(r"[a-z0-9']+", text.lower()) if w not in STOP and len(w) > 1]


def load_passages():
    passages = []
    for path in sorted(FILES.glob("*.md")):
        title, heading, buffer = path.stem.replace("_", " ").title(), "", []
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
            elif line.startswith("## "):
                if buffer:
                    passages.append({"source": f"{title}: {heading}", "text": " ".join(buffer)})
                heading, buffer = line[3:].strip(), []
            elif line.strip():
                buffer.append(line.strip())
        if buffer:
            passages.append({"source": f"{title}: {heading}", "text": " ".join(buffer)})
    return passages


PASSAGES = load_passages()
_DOCS = [Counter(words(p["source"] + " " + p["text"])) for p in PASSAGES]
_DF = Counter(w for doc in _DOCS for w in doc)
_AVG = sum(sum(d.values()) for d in _DOCS) / max(1, len(_DOCS))


def _stem(word):
    return word[:-1] if word.endswith("s") and len(word) > 3 else word


def search(question, limit=2):
    query = {_stem(w) for w in words(question)}
    scored = []
    n = len(_DOCS)
    for passage, doc in zip(PASSAGES, _DOCS):
        stems = Counter()
        for w, c in doc.items():
            stems[_stem(w)] += c
        length = sum(doc.values())
        score = 0.0
        for term in query:
            tf = stems.get(term, 0)
            if not tf:
                continue
            df = sum(1 for d in _DOCS if any(_stem(w) == term for w in d))
            idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
            score += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * length / _AVG))
        if score >= MIN_SCORE:
            scored.append((score, passage))
    scored.sort(key=lambda item: -item[0])
    return [p for _, p in scored[:limit]]
