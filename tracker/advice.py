"""Safety rulebook: short actions drawn from NWS, Ready.gov and PG&E guidance."""

RULES = [
    # (keywords matched against the alert's event name, advice lines)
    (("flash flood",), [
        "Move to higher ground if water is rising near you.",
        "Never drive or walk through flooded roads: 6 inches of moving water can knock you down.",
        "Stay away from Llagas, Coyote and West Little Llagas creek banks.",
    ]),
    (("flood",), [
        "Avoid low underpasses and creek trails.",
        "Move cars off low streets and keep drains near your home clear.",
        "Sandbags: check Morgan Hill or Santa Clara County sandbag sites.",
    ]),
    (("high wind", "wind advisory", "wind"), [
        "Charge phones and battery packs now in case the power goes out.",
        "Bring in or tie down patio furniture, bins and decorations.",
        "Stay clear of downed power lines and call 911 if you see one.",
    ]),
    (("winter storm", "storm"), [
        "Charge devices and keep a flashlight handy.",
        "Leave extra time for travel and avoid driving at the storm's peak.",
    ]),
    (("debris flow", "landslide", "mudslide"), [
        "Watch for mud or falling rocks on hillside roads.",
        "If you live below a steep slope, be ready to leave quickly.",
    ]),
    (("heavy rain", "rain"), [
        "Clear gutters and storm drains near your home.",
        "Watch for mudslides on hillside roads and burn scars.",
        "Leave extra time on US-101 and Monterey Road.",
    ]),
    (("power outage", "outage"), [
        "Keep the fridge and freezer closed: food stays cold about 4 hours.",
        "Unplug electronics to protect them from surges when power returns.",
        "Never run a generator or grill indoors.",
    ]),
    (("closure", "closed"), [
        "Check 511.org or a maps app for a detour before you leave.",
    ]),
    (("incident", "crash", "collision"), [
        "Expect delays and check 511.org before you leave.",
    ]),
    (("creek", "river"), [
        "Stay away from creek banks; they can give way when soaked.",
        "Do not drive through water over roads near creek crossings.",
    ]),
]


def advice_for(text):
    """Return up to 3 advice lines for the first rule whose keyword is in text."""
    lowered = (text or "").lower()
    for keywords, lines in RULES:
        if any(k in lowered for k in keywords):
            return lines[:3]
    return []


def format_advice(lines):
    if not lines:
        return ""
    return "\n\nWhat to do:\n" + "\n".join(f"- {line}" for line in lines)
