"""Deterministic checks. The AI only reads photos; these rules decide the flags."""
import re
STEPS = {  # key: (type, question for the vision model)
    "roof": ("text", "Describe the roof and visible obstructions."),
    "panels": ("panels", "Count the solar panels visible."),
    "mount": ("text", "Describe the mounting structure visible."),
    "inverter": ("serial", "Read the inverter serial number."),
    "meter": ("number", "Read the meter reading as a number."),
    "cable": ("text", "Describe the visible DC cable routing."),
    "earth": ("text", "Say whether an earthing connection is visible."),
}
EXPERT = {"mount", "cable", "earth"}
HI = "zero ek do teen chaar paanch chhe saat aath nau das gyarah barah terah chaudah pandrah".split()
EN = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen".split()

def parse_number(text):
    m = re.search(r"\d+(\.\d+)?", text.replace(",", ""))
    if m:
        return float(m[0]) if "." in m[0] else int(m[0])
    for word in text.lower().split():
        for words in (HI, EN):
            if word in words:
                return words.index(word)
    return None

def norm(text):
    return re.sub(r"[^A-Z0-9]", "", str(text).upper())

def is_safety_request(text):
    return bool(re.search(r"\bsafe\b|certif|approve|surakshit|सुरक्षित|सेफ", text, re.I))

def parse_value(key, answer):
    kind = STEPS[key][0]
    if kind in ("panels", "number"):
        return parse_number(answer)
    return (norm(answer) if kind == "serial" else answer.strip()) or None

def check_document(ai, job):
    """Compare fields read from a work order with the job record. Missing fields are flagged, never guessed."""
    fields = ai.get("value") if ai else None
    if not isinstance(fields, dict):
        return {}, ["Document not machine-read: check it manually"]
    flags = []
    for key, same in (("site", lambda v: norm(v) == norm(job["site"])),
                      ("serial", lambda v: norm(v) == norm(job["serial"])),
                      ("panels", lambda v: parse_number(str(v)) == job["panels"])):
        found = fields.get(key)
        if found in (None, ""):
            flags.append(f"Document: {key} not found")
        elif not same(found):
            flags.append(f"Document conflict: {key} is {found}, job says {job[key]}")
    if ai.get("confidence") != "high":
        flags.append("Document: low reading confidence")
    return {k: fields.get(k) for k in ("site", "serial", "panels")}, flags

def evaluate(key, value, ai, job, quality):
    kind, flags = STEPS[key][0], list(quality)
    read = ai.get("value") if ai else None
    if not ai:
        flags.append("Not machine-checked: AI unavailable")
    elif kind != "text":
        if read in (None, "") or ai.get("confidence") != "high":
            flags.append("Unreadable: AI is not confident")
        if read not in (None, ""):
            same = norm(read) == value if kind == "serial" else parse_number(str(read)) == value
            if not same:
                flags.append(f"Conflict: you said {value}, photo reads {read}")
    if kind == "serial" and value != norm(job["serial"]):
        flags.append(f"Job sheet mismatch: expected serial {job['serial']}")
    if kind == "panels" and value != job["panels"]:
        flags.append(f"Job sheet mismatch: expected {job['panels']} panels")
    if key in EXPERT:
        flags.append("Expert review: a qualified person must check this")
    return flags
