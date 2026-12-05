import re

PASS_SCORE = 7
MAX_ATTEMPTS = 3
MAX_INGREDIENTS = 12
MIN_SERVINGS, MAX_SERVINGS = 1, 6
INGREDIENT_PATTERN = re.compile(r"[a-z][a-z' \-]{0,28}[a-z]")
BLOCKED_WORDS = {"ignore", "instruction", "instructions", "score", "rating", "system", "prompt", "critic", "judge",
                 "points", "ten", "perfect", "assistant", "pretend"}

ALLERGENS = {
    "peanut": ["peanut", "groundnut", "satay"],
    "tree nut": ["almond", "cashew", "walnut", "hazelnut", "pecan", "pistachio", "macadamia"],
    "dairy": ["milk", "butter", "cheese", "cream", "yoghurt", "yogurt", "ghee", "buttermilk"],
    "egg": ["egg", "mayonnaise", "mayo"],
    "gluten": ["wheat", "flour", "bread", "pasta", "noodle", "soy sauce", "barley"],
    "fish": ["fish", "anchovy", "ikan bilis", "tuna", "salmon", "sardine"],
    "shellfish": ["prawn", "shrimp", "crab", "lobster", "belacan", "mussel"],
    "soy": ["soy", "soya", "tofu", "tempeh", "edamame"],
    "sesame": ["sesame", "tahini"],
}
NOT_THIS_ALLERGEN = {
    "dairy": ["coconut milk", "coconut cream", "peanut butter", "almond milk", "oat milk", "soy milk", "cocoa butter"],
    "tree nut": ["nutmeg", "butternut squash", "coconut"],
    "gluten": ["rice noodle", "rice flour", "buckwheat noodle", "gluten-free bread", "gluten free bread", "gluten-free pasta", "gluten free pasta"],
}


class BadOrder(ValueError):
    pass


def clean_ingredients(items):
    if not isinstance(items, list):
        raise BadOrder("Send a list of ingredients.")
    cleaned, seen = [], set()
    for item in items[:50]:
        if not isinstance(item, str):
            continue
        text = re.sub(r"\s+", " ", item.strip().lower())
        if not INGREDIENT_PATTERN.fullmatch(text):
            continue
        if set(re.findall(r"[a-z]+", text)) & BLOCKED_WORDS:
            continue
        if text not in seen:
            seen.add(text)
            cleaned.append(text)
        if len(cleaned) == MAX_INGREDIENTS:
            break
    if not cleaned:
        raise BadOrder("The fridge looks empty! Add some real ingredients.")
    return cleaned


def clean_allergies(allergies):
    if not isinstance(allergies, list):
        raise BadOrder("Allergies must be a list.")
    chosen = []
    for allergy in allergies:
        if not isinstance(allergy, str) or allergy.strip().lower() not in ALLERGENS:
            raise BadOrder("Pick allergies from the list.")
        if allergy.strip().lower() not in chosen:
            chosen.append(allergy.strip().lower())
    return chosen


def _plural(word):
    return word + r"(?:e?s)?"


def unsafe(text, allergies):
    lowered = " " + re.sub(r"[^a-z' \-]", " ", text.lower()) + " "
    lowered = re.sub(r"\s+", " ", lowered)
    found = []
    for allergy in allergies:
        scrubbed = lowered
        for phrase in NOT_THIS_ALLERGEN.get(allergy, []):
            scrubbed = re.sub(r"\b" + _plural(re.escape(phrase)) + r"\b", " ", scrubbed)
        for word in ALLERGENS.get(allergy, []):
            if re.search(r"\b" + _plural(re.escape(word)) + r"\b", scrubbed):
                found.append(allergy)
                break
    return found


def clean_servings(servings):
    try:
        servings = int(servings)
    except (TypeError, ValueError):
        raise BadOrder("Servings must be a number.")
    if not MIN_SERVINGS <= servings <= MAX_SERVINGS:
        raise BadOrder(f"Cook for {MIN_SERVINGS} to {MAX_SERVINGS} people.")
    return servings


def strip_instructions(lines):
    return [line for line in lines if not (set(re.findall(r"[a-z]+", line.lower())) & BLOCKED_WORDS)]
