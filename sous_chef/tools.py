"""Tools for the sous chef: recipe lookup, kitchen timers and unit conversion.

Ingredient names arrive from speech, in Turkish or English, with plurals and
suffixes ("domatesler", "yumurtam", "eggs"). `normalize_ingredient` maps them
to one English key used in recipes.json.
"""

from __future__ import annotations

import difflib
import json
import os
import time
from pathlib import Path

_RECIPES: list[dict] = json.loads(
    (Path(__file__).parent / "recipes.json").read_text(encoding="utf-8")
)

# Things almost every kitchen has. A recipe is not blocked by these.
BASICS = {"salt", "water", "oil", "olive oil", "black pepper", "sugar", "pepper flakes"}

# Spoken name -> key in recipes.json. Keys are folded (see _fold).
_ALIASES = {
    "egg": ["yumurta", "egg"],
    "tomato": ["domates", "tomato"],
    "green pepper": ["biber", "yesil biber", "sivri biber", "carliston", "carliston biber",
                     "dolmalik biber", "kapya", "kapya biber", "pepper", "green pepper",
                     "bell pepper", "capsicum"],
    "butter": ["tereyagi", "tereyag", "butter"],
    "salt": ["tuz", "salt"],
    "pepper flakes": ["pul biber", "kirmizi biber", "chili flakes", "pepper flakes", "red pepper flakes"],
    "black pepper": ["karabiber", "kara biber", "black pepper"],
    "red lentil": ["mercimek", "kirmizi mercimek", "lentil", "red lentil"],
    "onion": ["sogan", "kuru sogan", "onion"],
    "carrot": ["havuc", "carrot"],
    "potato": ["patates", "potato"],
    "water": ["su", "water"],
    "cumin": ["kimyon", "cumin"],
    "lemon": ["limon", "lemon", "lemon juice", "limon suyu"],
    "bulgur": ["bulgur", "pilavlik bulgur", "bulghur", "cracked wheat"],
    "fine bulgur": ["ince bulgur", "koftelik bulgur", "fine bulgur"],
    "rice": ["pirinc", "rice"],
    "tomato paste": ["salca", "domates salcasi", "tomato paste"],
    "pepper paste": ["biber salcasi", "pepper paste"],
    "dried mint": ["nane", "kuru nane", "mint", "dried mint"],
    "yogurt": ["yogurt", "yoghurt"],
    "flour": ["un", "flour"],
    "dried beans": ["kuru fasulye", "fasulye", "beans", "white beans", "dried beans"],
    "oil": ["yag", "sivi yag", "aycicek yagi", "oil", "sunflower oil", "vegetable oil"],
    "olive oil": ["zeytinyagi", "zeytin yagi", "olive oil"],
    "chickpeas": ["nohut", "chickpea", "chickpeas", "garbanzo"],
    "orzo": ["sehriye", "arpa sehriye", "orzo", "vermicelli"],
    "eggplant": ["patlican", "eggplant", "aubergine"],
    "minced meat": ["kiyma", "minced meat", "ground beef", "ground meat", "mince"],
    "garlic": ["sarimsak", "garlic"],
    "sugar": ["seker", "toz seker", "sugar"],
    "parsley": ["maydanoz", "parsley"],
    "green beans": ["taze fasulye", "green beans", "string beans"],
    "spring onion": ["yesil sogan", "taze sogan", "spring onion", "scallion", "green onion"],
    "pomegranate molasses": ["nar eksisi", "pomegranate molasses"],
    "cucumber": ["salatalik", "hiyar", "cucumber"],
    "yufka": ["yufka", "phyllo", "filo", "phyllo dough"],
    "white cheese": ["beyaz peynir", "peynir", "feta", "white cheese", "cheese", "lor"],
    "kasar cheese": ["kasar", "kasar peyniri", "cheddar", "kashar"],
    "bread": ["ekmek", "bayat ekmek", "bread", "breadcrumbs", "galeta unu"],
    "chicken": ["tavuk", "tavuk gogsu", "tavuk but", "chicken", "chicken breast"],
    "vinegar": ["sirke", "vinegar"],
    "sucuk": ["sucuk", "turkish sausage", "sausage"],
    "zucchini": ["kabak", "sakiz kabagi", "zucchini", "courgette"],
    "dill": ["dereotu", "dere otu", "dill"],
    "pasta": ["makarna", "spagetti", "pasta", "spaghetti", "penne"],
    "milk": ["sut", "milk"],
    "rice flour": ["pirinc unu", "rice flour"],
    "cinnamon": ["tarcin", "cinnamon"],
    "semolina": ["irmik", "semolina"],
    "pine nuts": ["dolmalik fistik", "cam fistigi", "pine nuts"],
    "spinach": ["ispanak", "spinach"],
}

# Having the key on the left also covers the keys on the right.
_COVERS = {
    "bulgur": {"fine bulgur"},
    "fine bulgur": {"bulgur"},
    "white cheese": {"kasar cheese"},
    "kasar cheese": {"white cheese"},
    "oil": {"olive oil"},
    "olive oil": {"oil"},
}

_FOLD = str.maketrans("çğıöşüâîû", "cgiosuaiu")

# Turkish suffixes, longest first: plurals, possessives, accusative.
_TR_SUFFIXES = sorted(
    ["lerim", "larim", "lerin", "larin", "leri", "lari", "ler", "lar",
     "imiz", "umuz", "im", "um", "in", "un", "m", "i", "u", "yi", "yu", "si", "su", "ni", "nu"],
    key=len, reverse=True,
)


def _fold(text: str) -> str:
    """Lowercases with Turkish rules and drops diacritics: 'Soğanlar' -> 'soganlar'."""
    text = text.replace("I", "ı").replace("İ", "i").lower()
    text = text.translate(_FOLD)
    return " ".join("".join(c if c.isalnum() or c.isspace() else " " for c in text).split())


_LOOKUP = {_fold(spoken): key for key, names in _ALIASES.items() for spoken in names}


def normalize_ingredient(name: str) -> str | None:
    """Maps a spoken ingredient name to its recipe key, or None if unknown."""
    text = _fold(name)
    if not text:
        return None
    candidates = [text]
    # English plurals: tomatoes, eggs.
    for suffix in ("es", "s"):
        if text.endswith(suffix):
            candidates.append(text[: -len(suffix)])
    # Turkish suffixes on the last word: "domatesler", "yesil soganlar", "kabagi".
    words = text.split()
    last = words[-1]
    for suffix in _TR_SUFFIXES:
        if last.endswith(suffix) and len(last) - len(suffix) >= 2:
            stem = last[: -len(suffix)]
            for fixed in (stem, stem[:-1] + "k" if stem.endswith("g") else stem):
                candidates.append(" ".join(words[:-1] + [fixed]))
    for candidate in candidates:
        if candidate in _LOOKUP:
            return _LOOKUP[candidate]
    # Last resort: a close spelling ("domates" heard as "domatez").
    close = difflib.get_close_matches(text, _LOOKUP.keys(), n=1, cutoff=0.85)
    return _LOOKUP[close[0]] if close else None


def _split(ingredients: list[str] | str) -> list[str]:
    if isinstance(ingredients, str):
        ingredients = [ingredients]
    parts: list[str] = []
    for item in ingredients:
        for piece in str(item).replace(" ve ", ",").replace(" and ", ",").split(","):
            if piece.strip():
                parts.append(piece.strip())
    return parts


def find_recipe(ingredients: list[str]) -> dict:
    """Finds recipes the user can cook with the ingredients they have.

    Call this when the user tells you what is in their kitchen. Basics such as
    salt, oil and water are assumed. Returns recipe names with a one-line
    summary and what is missing. Read out only the names first; call
    get_recipe for the full recipe once the user picks one.

    Args:
        ingredients: Ingredients the user has, in Turkish or English, e.g.
            ["yumurta", "domates", "biber"].
    """
    spoken = _split(ingredients)
    have: set[str] = set()
    unknown: list[str] = []
    for item in spoken:
        key = normalize_ingredient(item)
        if key:
            have.add(key)
        else:
            unknown.append(item)
    for key in list(have):
        have |= _COVERS.get(key, set())

    scored = []
    for recipe in _RECIPES:
        needed = [i["item"] for i in recipe["ingredients"]
                  if not i.get("optional") and i["item"] not in BASICS]
        missing = [i for i in needed if i not in have]
        used = [i for i in needed if i in have]
        if not used or len(missing) > 2:
            continue
        scored.append((len(missing), -len(used), recipe, missing))
    scored.sort(key=lambda s: (s[0], s[1]))

    return {
        "understood_ingredients": sorted(have),
        "not_recognized": unknown,
        "recipes": [
            {
                "id": recipe["id"],
                "name": recipe["name"],
                "summary": recipe["summary"],
                "minutes": recipe["minutes"],
                "missing": missing,
            }
            for _, _, recipe, missing in scored[:5]
        ],
    }


def get_recipe(recipe: str) -> dict:
    """Returns one full recipe: ingredients with amounts, steps and allergens.

    Call this after the user picks a recipe. Read the steps one at a time.

    Args:
        recipe: The recipe id or name, e.g. "menemen" or "Mercimek Çorbası".
    """
    wanted = _fold(recipe).replace(" ", "-")
    by_key = {r["id"]: r for r in _RECIPES}
    by_key.update({_fold(r["name"]).replace(" ", "-"): r for r in _RECIPES})
    match = by_key.get(wanted)
    if match is None:
        close = difflib.get_close_matches(wanted, by_key.keys(), n=1, cutoff=0.6)
        match = by_key[close[0]] if close else None
    if match is None:
        return {"error": f"No recipe called '{recipe}'.",
                "available": [r["name"] for r in _RECIPES]}
    return {
        "id": match["id"],
        "name": match["name"],
        "minutes": match["minutes"],
        "servings": match["servings"],
        "ingredients": [
            f'{i["amount"]} {i["item"]}' + (" (optional)" if i.get("optional") else "")
            for i in match["ingredients"]
        ],
        "steps": match["steps"],
        "contains_allergens": match["allergens"],
        "allergen_note": "Allergen list is for guidance only; always check labels.",
    }


def set_timer(label: str, minutes: float) -> dict:
    """Starts a kitchen timer. The user's screen shows the countdown and rings.

    Args:
        label: What the timer is for, e.g. "makarna" or "pilav demlenmesi".
        minutes: Length of the timer in minutes, e.g. 10 or 0.5.
    """
    try:
        minutes = float(minutes)
    except (TypeError, ValueError):
        return {"error": "minutes must be a number"}
    if not 0 < minutes <= 240:
        return {"error": "minutes must be between 0 and 240"}
    seconds = round(minutes * 60)
    if os.getenv("TIMER_TEST_SECONDS"):  # local testing: every timer rings after this many seconds
        seconds = int(os.environ["TIMER_TEST_SECONDS"])
    return {
        "status": "started",
        "label": label,
        "seconds": seconds,
        "ends_at_unix": round(time.time()) + seconds,
    }


# Volume in millilitres. Turkish kitchen measures use Turkish sizes.
_VOLUME_ML = {
    "ml": 1, "milliliter": 1, "millilitre": 1, "mililitre": 1,
    "l": 1000, "liter": 1000, "litre": 1000,
    "cup": 240, "us cup": 240,
    "su bardagi": 200, "bardak": 200, "water glass": 200,
    "cay bardagi": 100, "tea glass": 100,
    "tablespoon": 15, "tbsp": 15, "yemek kasigi": 15,
    "dessert spoon": 10, "tatli kasigi": 10,
    "teaspoon": 5, "tsp": 5, "cay kasigi": 2.5,
    "fl oz": 29.57, "fluid ounce": 29.57,
}
_WEIGHT_G = {
    "g": 1, "gram": 1, "gr": 1, "kg": 1000, "kilogram": 1000, "kilo": 1000,
    "oz": 28.35, "ounce": 28.35, "lb": 453.6, "pound": 453.6,
}
# Grams per millilitre, for volume <-> weight.
_DENSITY = {
    "water": 1.0, "milk": 1.03, "yogurt": 1.05, "flour": 0.53, "sugar": 0.85,
    "rice": 0.85, "bulgur": 0.75, "fine bulgur": 0.75, "red lentil": 0.8,
    "butter": 0.96, "oil": 0.92, "olive oil": 0.92, "semolina": 0.7,
    "salt": 1.2, "tomato paste": 1.1,
}


def _unit(name: str) -> str:
    unit = _fold(name)
    if unit.endswith("s") and unit[:-1] in _VOLUME_ML | _WEIGHT_G:
        unit = unit[:-1]
    return unit


def convert_units(amount: float, from_unit: str, to_unit: str, ingredient: str = "") -> dict:
    """Converts kitchen amounts: cups, spoons, ml, grams, ounces, °C and °F.

    Turkish measures are supported: su bardağı (200 ml), çay bardağı,
    yemek kaşığı, tatlı kaşığı, çay kaşığı. Converting between volume and
    weight needs the ingredient, e.g. flour or sugar.

    Args:
        amount: The amount to convert, e.g. 2.
        from_unit: The unit it is in, e.g. "su bardağı", "cup", "F".
        to_unit: The unit wanted, e.g. "gram", "ml", "C".
        ingredient: Optional ingredient, needed for volume <-> weight.
    """
    try:
        amount = float(amount)
    except (TypeError, ValueError):
        return {"error": "amount must be a number"}
    src, dst = _unit(from_unit), _unit(to_unit)

    temps = {"c": "C", "celsius": "C", "santigrat": "C", "derece": "C",
             "f": "F", "fahrenheit": "F"}
    if src in temps and dst in temps:
        a, b = temps[src], temps[dst]
        value = amount if a == b else (amount * 9 / 5 + 32 if a == "C" else (amount - 32) * 5 / 9)
        return {"result": round(value), "unit": b}

    if src in _VOLUME_ML and dst in _VOLUME_ML:
        value = amount * _VOLUME_ML[src] / _VOLUME_ML[dst]
    elif src in _WEIGHT_G and dst in _WEIGHT_G:
        value = amount * _WEIGHT_G[src] / _WEIGHT_G[dst]
    elif (src in _VOLUME_ML) != (dst in _VOLUME_ML) and {src, dst} <= (_VOLUME_ML.keys() | _WEIGHT_G.keys()):
        key = normalize_ingredient(ingredient) if ingredient else None
        density = _DENSITY.get(key or "")
        if density is None:
            return {"error": "Converting volume and weight needs a known ingredient, e.g. flour, sugar, rice."}
        if src in _VOLUME_ML:
            value = amount * _VOLUME_ML[src] * density / _WEIGHT_G[dst]
        else:
            value = amount * _WEIGHT_G[src] / density / _VOLUME_ML[dst]
    else:
        return {"error": f"Cannot convert '{from_unit}' to '{to_unit}'."}
    return {"result": round(value, 1 if value < 10 else 0), "unit": to_unit,
            "note": "Approximate; kitchen measures vary."}
