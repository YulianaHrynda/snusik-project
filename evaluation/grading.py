import re

UNITS = [
    (r"трлн|трильйон\w*|trillion|tn\b", 1e12),
    (r"млрд|мільярд\w*|billion|bn\b", 1e9),
    (r"млн|мільйон\w*|million|mln\b", 1e6),
    (r"тис\.?|тисяч\w*|thousand", 1e3),
]
NUMBER = re.compile(r"\d+(?:[   ,.]\d{3})+(?:[.,]\d+)?(?!\d)|\d+(?:[.,]\d+)?")


def parse_number(token):
    compact = re.sub(r"[   ]", "", token)
    if re.fullmatch(r"\d{1,3}([.,]\d{3})+", compact) and (len(re.findall(r"[.,]", compact)) > 1 or "," in compact):
        return float(re.sub(r"[.,]", "", compact))
    last = max(compact.rfind(","), compact.rfind("."))
    if last < 0:
        return float(compact)
    return float(re.sub(r"[.,]", "", compact[:last]) + "." + compact[last + 1 :])


def numbers(text):
    text = text.replace("**", "")
    found = []
    for match in NUMBER.finditer(text):
        value = parse_number(match.group())
        found.append((value, value))
        tail = text[match.end() : match.end() + 14].lstrip("   ")
        for pattern, factor in UNITS:
            if re.match(pattern, tail, re.IGNORECASE):
                decimals = re.search(r"[.,](\d+)$", match.group())
                step = factor / 10 ** (len(decimals.group(1)) if decimals else 0)
                found.append((value * factor - step / 2, value * factor + step / 2))
    return found


def number_matches(expected, text):
    if float(expected).is_integer() and abs(expected) < 1e7:
        return any(low == high == expected for low, high in numbers(text))
    tolerance = 0.005 if abs(expected) < 1000 else 1.0
    relative_cap = 0.01 * abs(expected)
    return any(
        low - tolerance <= expected <= high + tolerance and high - low <= relative_cap for low, high in numbers(text)
    )


def region_matches(region, text):
    stem = "київ" if region == "м. Київ" else re.sub(r"а$", "", region.split()[0].lower())
    english = {
        "м. Київ": "kyiv", "Київська область": "kyiv", "Дніпропетровська область": "dnipro",
        "Львівська область": "lviv", "Одеська область": "ode", "Харківська область": "kharkiv",
        "Вінницька область": "vinnyts", "Полтавська область": "poltava",
    }.get(region)
    lowered = text.lower()
    return stem in lowered or bool(english and english in lowered)


def grade(case, expected, answer):
    text = answer["text"]
    if answer.get("error"):
        return False
    if case["kind"] == "values":
        return number_matches(float(expected[0]), text)
    if case["kind"] == "ids":
        return all(value in text for value in expected)
    if case["kind"] == "region":
        return all(region_matches(value, text) for value in expected)
    if case["kind"] == "search":
        titles = [(s["title"] or "").lower() for s in answer["sources"][:8]]
        hits = sum(any(word in title for word in case["words"]) for title in titles)
        return len(titles) >= 3 and hits / len(titles) >= 0.7
    return None
