from shared.arcade import setting

MIN_PASSWORD = 10
MAX_PASSWORD = 256
USERNAME_PATTERN = r"[A-Za-z0-9_]{3,20}"
RESERVED_NAMES = {"admin", "administrator", "root", "moderator", "mod", "system", "support", "gigsy", "mayorpip",
                  "mayor_pip", "staff", "null", "undefined", "anonymous"}
OFFENSIVE_PARTS = {"fuck", "shit", "bitch", "cunt", "nigg", "fag", "slut", "whore", "dick", "pussy", "rape", "nazi",
                   "hitler", "porn", "sex", "bodoh", "babi", "sial", "puki", "pantat"}
COMMON_PASSWORDS = {"password123", "1234567890", "qwertyuiop", "password1234", "iloveyou123", "123456789a",
                    "abcdefghij", "qwerty12345", "letmein1234", "welcome123", "monkey12345", "dragon12345",
                    "football123", "baseball123", "sunshine123", "princess123", "1q2w3e4r5t", "passw0rd123",
                    "0987654321", "1111111111", "aaaaaaaaaa", "admin12345", "superman123", "trustno1234"}
RESET_MINUTES = 30
SITE_URL = setting("SITE_URL", "http://localhost:3100")

ACCESS_MINUTES = 15
REFRESH_DAYS = 7
JWT_ALGORITHM = "HS256"
ACCESS_COOKIE = "gigsy_access"
REFRESH_COOKIE = "gigsy_refresh"

LIMITS = {
    "login": (5, 900),
    "register": (10, 3600),
    "forgot": (3, 3600),
    "action": (30, 60),
    "poll": (180, 60),
    "new_game": (10, 3600),
    "board": (60, 60),
    "account": (10, 900),
}
_overrides = setting("LIMIT_OVERRIDES", "")
if _overrides:
    import json as _json
    for _rule, (_size, _window) in _json.loads(_overrides).items():
        LIMITS[_rule] = (int(_size), int(_window))

DAILY_MODEL_ACTIONS = int(setting("DAILY_MODEL_ACTIONS", "300"))
TRUSTED_PROXY_IPS = {ip.strip() for ip in setting("TRUSTED_PROXY_IPS", "127.0.0.1,::1").split(",") if ip.strip()}

PROFESSIONS = {
    "doctor": {"name": "Doctor", "district": "next", "building": "Hospital"},
    "mechanic": {"name": "Mechanic", "district": "next", "building": "Garage"},
    "firefighter": {"name": "Firefighter", "district": "next", "building": "Fire Station"},
}
