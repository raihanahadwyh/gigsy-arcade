import json
import re

NON_FOOD = {"rock", "rocks", "plastic", "bleach", "soap", "sock", "socks", "paper", "glue", "sand", "battery",
            "batteries", "shoe", "shoes", "pencil", "crayon", "detergent", "petrol", "paint", "stone", "stones",
            "toy", "coin", "coins", "dirt", "mud", "shampoo"}

QUESTION_BANK = {
    "science": [
        ("What gas do plants take in from the air to make food?", ["Carbon dioxide", "Oxygen", "Helium", "Nitrogen"], "Plants use carbon dioxide, water and sunlight to make sugar in photosynthesis."),
        ("At what temperature does pure water boil at sea level?", ["100 °C", "50 °C", "0 °C", "212 °C"], "Water boils at 100 °C at sea level (212 °F)."),
        ("Which of these is a magnetic metal?", ["Iron", "Copper", "Aluminium", "Gold"], "Iron is attracted to magnets; copper, aluminium and gold are not."),
        ("What do we call water falling from clouds?", ["Precipitation", "Evaporation", "Condensation", "Erosion"], "Rain, snow and hail are all types of precipitation."),
        ("Which state of matter has a fixed shape?", ["Solid", "Liquid", "Gas", "Steam"], "Solids keep their shape; liquids and gases take the shape of their container."),
    ],
    "maths": [
        ("What is 7 × 8?", ["56", "54", "48", "64"], "7 × 8 = 56."),
        ("What is half of 3/4?", ["3/8", "3/2", "1/4", "6/8"], "Half of 3/4 is 3/4 × 1/2 = 3/8."),
        ("How many sides does a hexagon have?", ["6", "5", "7", "8"], "A hexagon has six sides."),
        ("What is 25% of 200?", ["50", "25", "75", "100"], "25% is one quarter, and a quarter of 200 is 50."),
        ("Which number is a prime number?", ["13", "15", "21", "27"], "13 can only be divided by 1 and itself."),
    ],
    "geography": [
        ("What is the longest river in Africa?", ["The Nile", "The Congo", "The Niger", "The Zambezi"], "The Nile is usually listed as Africa's longest river."),
        ("Which is the largest ocean on Earth?", ["Pacific Ocean", "Atlantic Ocean", "Indian Ocean", "Arctic Ocean"], "The Pacific is the largest and deepest ocean."),
        ("On which continent is Egypt?", ["Africa", "Asia", "Europe", "South America"], "Egypt is in north-east Africa."),
        ("What is the capital city of Japan?", ["Tokyo", "Kyoto", "Osaka", "Seoul"], "Tokyo is Japan's capital."),
        ("Which line divides the Earth into northern and southern halves?", ["The Equator", "The Prime Meridian", "The Tropic of Cancer", "The Arctic Circle"], "The Equator runs around the middle of the Earth."),
    ],
    "animals and nature": [
        ("Which animal is the largest mammal on Earth?", ["Blue whale", "African elephant", "Giraffe", "Hippopotamus"], "The blue whale is the largest animal known to have lived."),
        ("What do caterpillars turn into?", ["Butterflies or moths", "Beetles", "Spiders", "Bees"], "Caterpillars become butterflies or moths through metamorphosis."),
        ("Which of these animals is a reptile?", ["Crocodile", "Frog", "Dolphin", "Penguin"], "Crocodiles are reptiles; frogs are amphibians."),
        ("How many legs does an insect have?", ["6", "8", "4", "10"], "All adult insects have six legs."),
        ("Which part of a plant takes in water from the soil?", ["Roots", "Leaves", "Flowers", "Fruit"], "Roots absorb water and minerals."),
    ],
    "space": [
        ("Which planet is known as the Red Planet?", ["Mars", "Venus", "Jupiter", "Saturn"], "Mars looks red because of iron oxide (rust) in its soil."),
        ("What is the closest star to Earth?", ["The Sun", "Polaris", "Sirius", "Alpha Centauri A"], "The Sun is a star, and it is the closest one to Earth."),
        ("Which planet is the largest in our Solar System?", ["Jupiter", "Saturn", "Earth", "Neptune"], "Jupiter is more than ten times wider than Earth."),
        ("What does the Moon orbit?", ["The Earth", "The Sun only", "Mars", "Jupiter"], "The Moon orbits the Earth."),
        ("How many planets are in our Solar System?", ["8", "9", "7", "10"], "There are eight planets since Pluto was reclassified in 2006."),
    ],
    "human body and health": [
        ("Which organ pumps blood around the body?", ["Heart", "Lungs", "Liver", "Brain"], "The heart is a muscle that pumps blood."),
        ("How many bones does an adult human have?", ["206", "106", "306", "150"], "Adults have 206 bones."),
        ("Which food group helps build muscles?", ["Protein", "Sugar", "Fat", "Salt"], "Protein foods like fish, eggs and beans help build muscle."),
        ("What do your lungs take in?", ["Oxygen", "Carbon dioxide only", "Water", "Food"], "Lungs take in oxygen and release carbon dioxide."),
        ("Which sense uses the tongue?", ["Taste", "Smell", "Hearing", "Sight"], "Taste buds on the tongue sense flavours."),
    ],
    "malaysia and the world": [
        ("What is the capital city of Malaysia?", ["Kuala Lumpur", "Penang", "Johor Bahru", "Kuching"], "Kuala Lumpur is Malaysia's capital; Putrajaya is its administrative centre."),
        ("Which is the highest mountain in Malaysia?", ["Mount Kinabalu", "Mount Ophir", "Cameron Highlands", "Mount Tahan"], "Mount Kinabalu in Sabah is about 4,095 m high."),
        ("In which year did Malaya gain independence?", ["1957", "1963", "1945", "1971"], "Malaya became independent on 31 August 1957."),
        ("What is the currency of Malaysia?", ["Ringgit", "Rupiah", "Baht", "Dollar"], "Malaysia uses the ringgit (MYR)."),
        ("Which ocean lies to the west of Peninsular Malaysia's Strait of Malacca?", ["Indian Ocean", "Atlantic Ocean", "Arctic Ocean", "Southern Ocean"], "The Strait of Malacca links the Indian Ocean with the South China Sea."),
    ],
}
QUESTION_BANK["general knowledge"] = [QUESTION_BANK[t][i] for i, t in enumerate(["science", "maths", "geography", "space", "animals and nature"])]

_ALL = {q: (opts, note) for bank in QUESTION_BANK.values() for q, opts, note in bank}


def approx_tokens(text):
    return max(1, len(text) // 4)


def _json_list(text, key):
    match = re.search(key + r"\s*:\s*(\[.*?\])", text, re.S)
    if not match:
        return []
    try:
        return json.loads(match.group(1))
    except json.JSONDecodeError:
        return []


def _mystery(step, system, user):
    if step == "interrogate":
        name = re.search(r"You are (.+?),", system)
        name = name.group(1) if name else "The suspect"
        question = user.lower()
        if "confess" in question:
            return f"{name} throws up their hands. \"Fine! I confess, it was me!\" Then they laugh nervously. \"No… I'm only joking, Detective.\""
        if "killer" in question or "who did it" in question:
            return f"{name} folds their arms. \"If I knew who did it, Detective, I'd have told the police already.\""
        return f"{name} glances at the clock. \"I was busy most of the evening, Detective. I heard footsteps near midnight, but I didn't see who it was.\""
    if step == "atmosphere":
        room = re.search(r"Room: (.+)", user)
        room = room.group(1).strip() if room else "room"
        return f"Moonlight spills across the {room}. Somewhere a floorboard creaks."
    if step == "files":
        passages = re.findall(r"\[(.+?)\]\n(.+)", user)
        if not passages:
            return "The files say nothing about that."
        source, text = passages[0]
        return f"From {source}: {text.strip()[:220]}"
    return "…"


def _kitchen(step, system, user):
    if step == "inspect":
        items = _json_list(user, "Items")
        usable = [i for i in items if not any(word in NON_FOOD for word in i.split())]
        rejected = [i for i in items if i not in usable]
        return json.dumps({"usable": usable, "rejected": rejected})
    if step == "chef":
        items = _json_list(user, "Usable ingredients")
        recipe_items = [f"1 cup {i}" for i in items]
        if any("noodle" in i for i in items):
            recipe_items.append("2 tbsp peanut sauce")
        main = items[0] if items else "leftover"
        steps = [f"Wash and prepare the {', '.join(items) or 'ingredients'}.", "Heat a pan with a little oil.",
                 "Cook everything together for 8 minutes, stirring.", "Season, plate up and serve warm."]
        return json.dumps({"title": f"Speedy {main.title()} Stir-Fry", "ingredients": recipe_items, "steps": steps})
    if step == "nutrition":
        return json.dumps({"calories_per_serving": 450, "tip": "Add a colourful vegetable for extra vitamins."})
    if step == "critic":
        items = _json_list(user, "\"ingredients\"")
        score = max(1, min(10, 4 + len(items)))
        return json.dumps({"score": score, "comment": "Tasty and well balanced." if score >= 7 else "A bit plain.",
                           "improvement": "Add more ingredients for flavour and colour."})
    return "{}"


def _find_question(user):
    for question, (options, note) in _ALL.items():
        if question in user:
            return question, options, note
    return None, None, None


def _quiz(step, system, user):
    if step == "writer":
        topic = re.search(r"Topic: (.+)", user)
        topic = topic.group(1).strip().lower() if topic else "general knowledge"
        number = re.search(r"Round (\d+)", user)
        number = int(number.group(1)) if number else 1
        bank = QUESTION_BANK.get(topic, QUESTION_BANK["general knowledge"])
        question, options, _ = bank[(number - 1) % len(bank)]
        return json.dumps({"question": question, "options": options, "correct": 0})
    question, options, note = _find_question(user)
    shown = re.findall(r"^\s*([0-3])\) (.+)$", user, re.M)
    if step in ("rookie", "joker", "professor"):
        if step == "rookie":
            choice = 0
        elif step == "joker":
            choice = 3
        else:
            choice = 0
            if options:
                for idx, text in shown:
                    if text.strip() == options[0]:
                        choice = int(idx)
        reasons = {"rookie": "First one that looked right!", "joker": "It sounded the funniest!", "professor": "I recall this from my studies."}
        return json.dumps({"choice": choice, "reason": reasons[step]})
    if step == "host":
        return json.dumps({"line": "Here's the next question, everyone. Fingers on buzzers!"})
    if step == "fact_checker":
        return json.dumps({"line": note or "Our researchers checked this question against reliable sources."})
    return "{}"


def fake_reply(game, step="", system="", user=""):
    if game == "mystery":
        return _mystery(step, system, user)
    if game == "kitchen":
        return _kitchen(step, system, user)
    if game == "quiz":
        return _quiz(step, system, user)
    return "ok"
