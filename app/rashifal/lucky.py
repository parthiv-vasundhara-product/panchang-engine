"""Lucky colour, number and day: a fixed traditional association per Moon sign.

Not calculated from transits and not part of the score. Each sign takes the colour, number and weekday of its
ruling planet (the usual Vedic/numerology table). Traditions differ, so this is one common convention, shown as general guidance.
"""
from __future__ import annotations

# Ruling planet of each sign, in RASHIS order (aries .. pisces).
RULERS = ("mars", "venus", "mercury", "moon", "sun", "mercury",
          "venus", "mars", "jupiter", "saturn", "saturn", "jupiter")

# planet -> (colour key, number). Numbers are the usual numerology values of the planet.
PLANET_LUCKY = {
    "sun": ("orange", 1),
    "moon": ("white", 2),
    "jupiter": ("yellow", 3),
    "mercury": ("green", 5),
    "venus": ("pink", 6),
    "saturn": ("blue", 8),
    "mars": ("red", 9),
}

# planet -> weekday key (the planet that rules that weekday).
PLANET_DAY = {"sun": "sunday", "moon": "monday", "mars": "tuesday", "mercury": "wednesday",
              "jupiter": "thursday", "venus": "friday", "saturn": "saturday"}

DAY_NAMES = {
    "en": {"sunday": "Sunday", "monday": "Monday", "tuesday": "Tuesday", "wednesday": "Wednesday",
           "thursday": "Thursday", "friday": "Friday", "saturday": "Saturday"},
    "hi": {"sunday": "रविवार", "monday": "सोमवार", "tuesday": "मंगलवार", "wednesday": "बुधवार",
           "thursday": "गुरुवार", "friday": "शुक्रवार", "saturday": "शनिवार"},
    "gu": {"sunday": "રવિવાર", "monday": "સોમવાર", "tuesday": "મંગળવાર", "wednesday": "બુધવાર",
           "thursday": "ગુરુવાર", "friday": "શુક્રવાર", "saturday": "શનિવાર"},
}

COLOR_NAMES = {
    "en": {"orange": "Orange", "white": "White", "yellow": "Yellow", "green": "Green",
           "pink": "Pink", "blue": "Blue", "red": "Red"},
    "hi": {"orange": "नारंगी", "white": "सफ़ेद", "yellow": "पीला", "green": "हरा",
           "pink": "गुलाबी", "blue": "नीला", "red": "लाल"},
    "gu": {"orange": "નારંગી", "white": "સફેદ", "yellow": "પીળો", "green": "લીલો",
           "pink": "ગુલાબી", "blue": "વાદળી", "red": "લાલ"},
}

BASIS = ("traditional association with the sign's ruling planet (colour, number and weekday); fixed for each sign, "
         "not calculated from transits and not part of the score")


def lucky_for(index: int, lang: str, planet_names: dict) -> dict:
    """`index` is the sign number 0..11; `planet_names` is engine.PLANET_NAMES."""
    ruler = RULERS[index]
    color, number = PLANET_LUCKY[ruler]
    return {
        "color": color,
        "colorLabel": COLOR_NAMES[lang][color],
        "number": number,
        "day": PLANET_DAY[ruler],
        "dayLabel": DAY_NAMES[lang][PLANET_DAY[ruler]],
        "rulingPlanet": ruler,
        "rulingPlanetLabel": planet_names[lang][ruler],
    }
