import random

LEGACY = {
    "marcus": {
        "name": "Aiden Adams",
        "characteristics": ["stoic", "bearded", "calm", "philosophical"],
        "curses": ["chem-sucker", "sinkhook", "fucking pig", "federal gangster", "murder jockey"]
    },
    "napoleon": {
        "name": 'Bladovich "Blake" Jughashvili',
        "characteristics": ["short", "intense", "militaristic", "ambitious"],
        "curses": ["synthrot", "neural-plushie", "prescription grade fool", "leakskull", "spiritual hernia"]
    },
    "cleopatra": {
        "name": "Alice Oliverae",
        "characteristics": ["regal", "serpentine", "charismatic", "patient"],
        "curses": ["joy thief", "state ghoul", "cashcop", "moonboot-licker", "chitterlings egg"]
    },
    "thatcher": {
        "name": "Nyx Singénero",
        "characteristics": ["detached", "strong", "unusual", "calculating"],
        "curses": ["state sponsored thug", "gas-cow", "auctioneer of justice", "unbelievably fucking stupid asshole", "viscera venture capitalist"]
    },
    "janitor": {
        "name": "Elliot Luka",
        "characteristics": ["quiet", "observant", "nervous", "diligent"],
        "curses": ["cheese dick", "pig bitch", "evolved yeast infection", "bureaucratic non-entity", "nosey fucking freak"]
    },
    "cook": {
        "name": "Adeline Malovega",
        "characteristics": ["reliable", "frenetic", "avoidant", "unpredictable"],
        "curses": ["Mr. Jerk", "death-jockey", "short-order disappointment", "needle-dick double bitch", "space-pig"]
    },
    "patron": {
        "name": "Alexander Hemlock",
        "characteristics": ["forgetful", "blasé", "lonely", "old-fashioned"],
        "curses": ["pussywillow", "cuck", "achey half-dead punk", "idiot child", "gun sucking piss sniffing shitheel"]
    }
}

EXTENDED = {
    "valerius": {
        "name": "Valerius Kane",
        "characteristics": ["arrogant", "wealthy", "vain", "cowardly"],
        "curses": ["trust fund waste", "silk-wrapped parasite", "neon peacock", "empty suit", "cowardly custard"]
    },
    "seraphina": {
        "name": "Seraphina Vance",
        "characteristics": ["cold", "efficient", "ruthless", "calculating"],
        "curses": ["ice queen", "corporate drone", "soul-sucking lawyer", "clockwork bitch", "cutthroat capitalist"]
    },
    "jax": {
        "name": "Jax Teller",
        "characteristics": ["reckless", "loyal", "brash", "unpredictable"],
        "curses": ["grease monkey", "loose cannon", "redneck rocket", "dumb muscle", "piston-head"]
    },
    "elara": {
        "name": "Elara Quinn",
        "characteristics": ["curious", "nervous", "brilliant", "anxious"],
        "curses": ["jittery nerd", "pencil pusher", "overthinking mess", "fragile egghead", "twitchy lab rat"]
    },
    "silas": {
        "name": "Silas Thorne",
        "characteristics": ["brooding", "mysterious", "quiet", "dangerous"],
        "curses": ["creepy bastard", "shadow lurker", "edgelord", "silent freak", "moody prick"]
    },
    "aria": {
        "name": "Aria Sterling",
        "characteristics": ["vibrant", "loud", "artistic", "temperamental"],
        "curses": ["drama queen", "airhead", "flaky artist", "attention whore", "starving creative"]
    },
    "magnus": {
        "name": "Magnus Stone",
        "characteristics": ["stubborn", "strong", "direct", "loyal"],
        "curses": ["brick wall", "meathead", "stubborn mule", "dense rock", "loyal dog"]
    },
    "lyra": {
        "name": "Lyra Cox",
        "characteristics": ["observant", "sly", "patient", "manipulative"],
        "curses": ["sneaky bitch", "spy", "two-faced snake", "puppet master", "smiling assassin"]
    },
    "orion": {
        "name": "Orion Black",
        "characteristics": ["proud", "noble", "honorable", "rigid"],
        "curses": ["stuck up", "holier-than-thou", "pretentious prick", "knight in rusty armor", "rigid fool"]
    },
    "cassius": {
        "name": "Cassius Clay",
        "characteristics": ["charming", "fast-talking", "smooth", "deceptive"],
        "curses": ["slick salesman", "con artist", "silver tongue", "greaseball", "charming snake"]
    },
    "nova": {
        "name": "Nova Starling",
        "characteristics": ["energetic", "optimistic", "naive", "bright"],
        "curses": ["bubbly idiot", "naive child", "perky pest", "delusional optimist", "sunshine moron"]
    },
    "dr_aris": {
        "name": "Dr. Aris Thorne",
        "characteristics": ["analytical", "detached", "precise", "skeptical"],
        "curses": ["cold fish", "robot", "know-it-all", "clinical bastard", "soulless scientist"]
    },
    "felix": {
        "name": "Felix Vane",
        "characteristics": ["sarcastic", "lazy", "clever", "jaded"],
        "curses": ["lazy bum", "smartass", "slacker", "cynical prick", "wasted potential"]
    }
}

RETIRED_AFTER_CLASSIC = {"thatcher"}

RETIRED_AS_KILLER = {
    "thatcher": ["classic"]
}

# Canonical metadata for pre-made cast members, from
# /sdcard/AIDS/RACF/AGERELATIONS.md. Ages stay locked in the Workshop;
# roles/relations are defaults.
CANONICAL = {
    # Legacy (Diner)
    "marcus":    {"age": 27, "role": "", "relation": "", "bonds": [],
                  "traits": ["apathetic", "melancholy", "working class", "calm"],
                  "curse_voice": "", "quadrant": "Left"},
    "napoleon":  {"age": 32, "role": "", "relation": "", "bonds": [],
                  "traits": ["pensive", "brooding", "preoccupied", "thoughtful"],
                  "curse_voice": "severe", "quadrant": "Left"},
    "cleopatra": {"age": 30, "role": "", "relation": "", "bonds": [],
                  "traits": ["confident", "elegant", "insightful", "methodical"],
                  "curse_voice": "mid", "quadrant": "Right"},
    "thatcher":  {"age": 43, "role": "", "relation": "", "bonds": [],
                  "traits": [], "curse_voice": "", "quadrant": ""},
    "janitor":   {"age": 46, "role": "", "relation": "", "bonds": [],
                  "traits": ["observant", "wary", "optimistic", "compassionate"],
                  "curse_voice": "mild", "quadrant": "Left"},
    "cook":      {"age": 22, "role": "", "relation": "", "bonds": [],
                  "traits": ["impulsive", "timid", "scatterbrained", "fragile"],
                  "curse_voice": "mild", "quadrant": "Left"},
    "patron":    {"age": 83, "role": "", "relation": "", "bonds": [],
                  "traits": ["oblivious", "blunt", "rigid", "pragmatic"],
                  "curse_voice": "mild", "quadrant": "Centrist"},
    # Extended
    "valerius":  {"age": 33, "role": "Stranger", "relation": "", "bonds": [
        {"target": "seraphina", "label": "Brother of Seraphina"},
        {"target": "aria", "label": "Aria's boyfriend"},
    ], "traits": ["witty", "rude", "volatile", "detached"],
       "curse_voice": "severe", "quadrant": "Right"},
    "seraphina": {"age": 30, "role": "Stranger", "relation": "", "bonds": [
        {"target": "valerius", "label": "Sister to Valerius"},
    ], "traits": ["shrewd", "composed", "domineering", "selfish"],
       "curse_voice": "", "quadrant": "Right"},
    "jax":       {"age": 25, "role": "Friend", "relation": "", "bonds": [
        {"target": "cook", "label": "Adeline's boyfriend"},
    ], "traits": ["compassionate", "selfless", "idealistic", "naive"],
       "curse_voice": "mid", "quadrant": "Left"},
    "elara":     {"age": 20, "role": "Friend", "relation": "", "bonds": [
        {"target": "cook", "label": "Adeline's roommate"},
    ], "traits": ["stoic", "warm", "whimsical", "inventive"],
       "curse_voice": "", "quadrant": "Apolitical"},
    "silas":     {"age": 36, "role": "Stranger", "relation": "", "bonds": [],
                  "traits": ["suspicious", "evasive", "tenacious", "worldly"],
                  "curse_voice": "severe", "quadrant": "Right"},
    "aria":      {"age": 31, "role": "Friend", "relation": "", "bonds": [
        {"target": "valerius", "label": "Valerius's girlfriend"},
    ], "traits": ["aloof", "earnest", "inquisitive", "enthusiastic"],
       "curse_voice": "mild", "quadrant": "Apolitical"},
    "magnus":    {"age": 38, "role": "Relative", "relation": "Sibling", "bonds": [
        {"target": "nova", "label": "Nova's older brother"},
        {"target": "victim", "label": "Marsha Stone's brother"},
    ], "traits": ["conventional", "patient", "composed", "blunt"],
       "curse_voice": "severe", "quadrant": "Centrist"},
    "lyra":      {"age": 24, "role": "Friend", "relation": "", "bonds": [
        {"target": "orion", "label": "Orion's friend"},
    ], "traits": ["vindictive", "impulsive", "brooding", "melancholy"],
       "curse_voice": "", "quadrant": "Centrist"},
    "orion":     {"age": 25, "role": "Friend", "relation": "", "bonds": [
        {"target": "lyra", "label": "Friend of Lyra"},
        {"target": "cassius", "label": "Boyfriend to Cassius"},
    ], "traits": ["traditional", "stubborn", "flashy", "conventional"],
       "curse_voice": "mild", "quadrant": "Right"},
    "cassius":   {"age": 22, "role": "Friend", "relation": "", "bonds": [
        {"target": "orion", "label": "Orion's boyfriend"},
    ], "traits": ["witty", "composed", "insightful", "meticulous"],
       "curse_voice": "mid", "quadrant": "Apolitical"},
    "nova":      {"age": 19, "role": "Stranger", "relation": "", "bonds": [
        {"target": "silas", "label": "Unknown acquaintance with Silas"},
        {"target": "magnus", "label": "Magnus's little sister"},
    ], "traits": ["aloof", "compassionate", "optimistic", "bubbly"],
       "curse_voice": "mild", "quadrant": "Centrist"},
    "dr_aris":   {"age": 42, "role": "Stranger", "relation": "", "bonds": [
        {"target": "nova", "label": "Nova's mother"},
    ], "traits": ["fastidious", "detached", "pensive", "observant"],
       "curse_voice": "severe", "quadrant": "Right"},
    "felix":     {"age": 23, "role": "Friend", "relation": "", "bonds": [
        {"target": "nova", "label": "Nova's boyfriend"},
    ], "traits": ["detached", "rude", "unfunny", "bold"],
       "curse_voice": "severe", "quadrant": "Centrist"},
}

for _k, _meta in CANONICAL.items():
    if _k in LEGACY:
        LEGACY[_k].update(_meta)
    if _k in EXTENDED:
        EXTENDED[_k].update(_meta)

MILD_CURSES = [
    "jerk", "creep", "idiot", "clown", "bore", "liar", "bully", "cheat", "snob",
    "snoop", "mooch", "coward", "dimwit", "fool", "oaf", "lout", "brute",
    "shrew", "gossip", "hack", "dork", "weasel", "twit", "lummox",
    "windbag", "busybody", "killjoy", "scrooge", "simpleton", "noodle",
]

PROFANE_TRAITS = {
    "short", "intense", "militaristic", "ambitious", "serpentine", "detached",
    "strong", "unusual", "calculating", "nervous", "frenetic", "unpredictable",
    "arrogant", "vain", "cold", "ruthless", "reckless", "brash", "brooding",
    "mysterious", "dangerous", "loud", "temperamental", "stubborn",
    "manipulative", "rigid", "fast-talking", "deceptive", "sarcastic",
    "jaded", "sly", "direct", "proud", "brutish", "violent",
}

_CURSE_POOLS = {"severe": set(), "mid": set(), "mild": set()}
_UNVOICED = set()
for _ck, _cv in list(LEGACY.items()) + list(EXTENDED.items()):
    _voice = (_cv.get("curse_voice") or "").strip().lower()
    if _voice not in _CURSE_POOLS:
        _UNVOICED.update(_cv.get("curses", []))
        continue
    _CURSE_POOLS[_voice].update(_cv.get("curses", []))
_CURSE_POOLS["mid"].update(_UNVOICED)
CURSE_POOLS = {k: sorted(v) for k, v in _CURSE_POOLS.items()}


def curses_for_voice(voice):
    v = (voice or "").strip().lower()
    if v in CURSE_POOLS and CURSE_POOLS[v]:
        return list(CURSE_POOLS[v])
    return list(MILD_CURSES)


def draw_curses(traits, rng=None, n=5, voice=None):
    rng = rng or random
    band = (voice or "").strip().lower()
    if band not in CURSE_POOLS:
        clean = [str(t).strip().lower() for t in (traits or []) if str(t).strip()]
        if clean:
            harsh = sum(1 for t in clean if t in PROFANE_TRAITS)
            band = "severe" if harsh * 2 >= len(clean) else "mild"
        else:
            band = "mild"
    main = curses_for_voice(band)
    picks = []
    if band == "severe":
        picks.extend(rng.sample(main, min(4, len(main))))
        soft = [m for m in MILD_CURSES if m not in picks]
        if soft:
            picks.append(rng.choice(soft))
    elif band == "mid":
        picks.extend(rng.sample(main, min(4, len(main))))
        soft = [m for m in MILD_CURSES if m not in picks]
        if soft:
            picks.append(rng.choice(soft))
    else:
        picks.extend(rng.sample(main, min(n, len(main))))
    return picks[:n]
