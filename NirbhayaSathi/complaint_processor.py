"""
Nirbhaya Sathi — complaint_processor.py
Conversational FIR pipeline:
  1. User describes complaint → auto-extract all possible fields
  2. Bot identifies missing MANDATORY fields → asks one at a time
  3. Once complete → generate FIR PDF
"""

import json
import os
import re
from datetime import datetime, timedelta
from groq import Groq
from langdetect import detect
from deep_translator import GoogleTranslator
from dotenv import load_dotenv

load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

# ─────────────────────────────────────────────────────────────────
# FIR FIELD SCHEMA
# Every field the PDF needs — mandatory = bot MUST collect
# ─────────────────────────────────────────────────────────────────
FIR_FIELDS = [
    # ── Mandatory (only the essentials — reduced to avoid too many questions) ──
    {"key": "complainant_name",    "label": "Complainant Name",    "mandatory": True,
     "question": "What is your full name?",
     "input_type": "text"},
    
    {"key": "complainant_phone",   "label": "Phone Number",        "mandatory": True,
     "question": "What is your contact phone number?",
     "input_type": "text", "placeholder": "e.g., 9876543210"},
    
    {"key": "incident_date",       "label": "Date of Incident",    "mandatory": True,
     "question": "When did the incident occur?",
     "input_type": "select",
     "allow_custom": True,
     "options": [
        {"id": "today", "label": "Today", "action_type": "select"},
        {"id": "yesterday", "label": "Yesterday", "action_type": "select"},
        {"id": "2_days_ago", "label": "2 days ago", "action_type": "select"},
        {"id": "1_week_ago", "label": "1 week ago", "action_type": "select"},
        {"id": "other_date", "label": "Other date (enter DD/MM/YYYY)", "action_type": "custom_input"},
     ]},
    
    {"key": "incident_time",       "label": "Time of Incident",    "mandatory": True,
     "question": "At what time did the incident occur?",
     "input_type": "select",
     "allow_custom": True,
     "options": [
        {"id": "6-8am", "label": "Early Morning (6-8 AM)", "action_type": "select"},
        {"id": "8-12pm", "label": "Morning (8 AM - 12 PM)", "action_type": "select"},
        {"id": "12-2pm", "label": "Afternoon (12-2 PM)", "action_type": "select"},
        {"id": "2-6pm", "label": "Afternoon (2-6 PM)", "action_type": "select"},
        {"id": "6-9pm", "label": "Evening (6-9 PM)", "action_type": "select"},
        {"id": "9pm-12am", "label": "Night (9 PM - 12 AM)", "action_type": "select"},
        {"id": "12am-6am", "label": "Late Night (12 AM - 6 AM)", "action_type": "select"},
        {"id": "exact_time", "label": "Exact time (enter HH:MM)", "action_type": "custom_input"},
     ]},
    
    {"key": "train_number",        "label": "Train Number",        "mandatory": True,
     "question": "What was the train number?",
     "input_type": "select",
     "allow_custom": True,
     "allow_skip": False,
     "options": [
        {"id": "write_train", "label": "Write Train Number", "action_type": "custom_input"},
        {"id": "skip_train", "label": "Skip / Not sure", "action_type": "skip"},
     ]},
    
    {"key": "incident_station",    "label": "Station / Location",  "mandatory": True,
     "question": "At which station or between which stations did the incident occur?",
     "input_type": "select",
     "allow_custom": True,
     "options": [
        {"id": "howrah", "label": "Howrah Junction", "action_type": "select"},
        {"id": "sealdah", "label": "Sealdah", "action_type": "select"},
        {"id": "bandel", "label": "Bandel Junction", "action_type": "select"},
        {"id": "burdwan", "label": "Burdwan", "action_type": "select"},
        {"id": "santragachi", "label": "Santragachi", "action_type": "select"},
        {"id": "barrackpore", "label": "Barrackpore", "action_type": "select"},
        {"id": "naihati", "label": "Naihati", "action_type": "select"},
        {"id": "barasat", "label": "Barasat", "action_type": "select"},
        {"id": "other_station", "label": "Other station (enter name)", "action_type": "custom_input"},
     ]},
    
    {"key": "crime_type",          "label": "Type of Incident",    "mandatory": True,
     "question": "What type of incident occurred?",
     "input_type": "select",
     "options": [
        {"id": "sexual_harassment", "label": "Sexual Harassment/Groping/Inappropriate Touch", "action_type": "select"},
        {"id": "molestation", "label": "Molestation", "action_type": "select"},
        {"id": "eve_teasing", "label": "Eve Teasing/Catcalling", "action_type": "select"},
        {"id": "stalking", "label": "Stalking/Following", "action_type": "select"},
        {"id": "physical_assault", "label": "Physical Assault/Beating", "action_type": "select"},
        {"id": "robbery", "label": "Robbery/Mugging", "action_type": "select"},
        {"id": "theft", "label": "Theft/Pickpocketing", "action_type": "select"},
        {"id": "chain_snatching", "label": "Chain/Jewelry Snatching", "action_type": "select"},
        {"id": "voyeurism", "label": "Voyeurism/Recording", "action_type": "select"},
        {"id": "rape", "label": "Rape/Sexual Assault", "action_type": "select"},
        {"id": "threat", "label": "Threat/Intimidation", "action_type": "select"},
        {"id": "verbal_abuse", "label": "Verbal Abuse/Insults", "action_type": "select"},
        {"id": "other", "label": "Other Incident", "action_type": "select"},
     ]},
    
    {"key": "crime_description",   "label": "Incident Description","mandatory": True,
     "question": "Please describe exactly what happened (in your own words).",
     "input_type": "textarea"},
    
    # ── Optional (asked after mandatory, user can skip) ──
    {"key": "complainant_age",     "label": "Age",                 "mandatory": False,
     "question": "What is your age group?",
     "input_type": "select",
     "allow_skip": True,
     "options": [
        {"id": "below_18", "label": "Below 18 years", "action_type": "select"},
        {"id": "18_30", "label": "18 - 30 years", "action_type": "select"},
        {"id": "30_50", "label": "30 - 50 years", "action_type": "select"},
        {"id": "above_50", "label": "Above 50 years", "action_type": "select"},
        {"id": "skip", "label": "Skip", "action_type": "skip"},
     ]},
    
    {"key": "complainant_gender",  "label": "Gender",              "mandatory": False,
     "question": "What is your gender?",
     "input_type": "select",
     "allow_skip": True,
     "allow_custom": True,
     "options": [
        {"id": "male", "label": "Male", "action_type": "select"},
        {"id": "female", "label": "Female", "action_type": "select"},
        {"id": "other", "label": "Other", "action_type": "select"},
        {"id": "prefer_not", "label": "Prefer not to say", "action_type": "select"},
        {"id": "custom", "label": "Write custom answer", "action_type": "custom_input"},
        {"id": "skip", "label": "Skip", "action_type": "skip"},
     ]},
    
    {"key": "complainant_address", "label": "Address",             "mandatory": False,
     "question": "What is your residential address?",
     "input_type": "text", "placeholder": "e.g., 123 Main St, Kolkata",
     "allow_skip": True,
     "options": [
        {"id": "current_address", "label": "Enter current address", "action_type": "custom_input"},
        {"id": "skip", "label": "Skip", "action_type": "skip"},
     ]},
    
    {"key": "coach",               "label": "Coach Number",        "mandatory": False,
     "question": "Which coach were you in?",
     "input_type": "select",
     "allow_skip": True,
     "allow_custom": True,
     "options": [
        {"id": "s1_s5", "label": "S1 - S5 (General)", "action_type": "select"},
        {"id": "s6_s10", "label": "S6 - S10 (General)", "action_type": "select"},
        {"id": "a1_a5", "label": "A1 - A5 (AC)", "action_type": "select"},
        {"id": "b1_b5", "label": "B1 - B5 (AC)", "action_type": "select"},
        {"id": "general", "label": "General", "action_type": "select"},
        {"id": "custom", "label": "Write coach number", "action_type": "custom_input"},
        {"id": "dont_know", "label": "Don't know", "action_type": "select"},
        {"id": "skip", "label": "Skip", "action_type": "skip"},
     ]},
    
    {"key": "accused_description", "label": "Accused Description", "mandatory": False,
     "question": "Can you describe the accused? (appearance, clothing, height, etc.)",
     "input_type": "textarea",
     "allow_skip": True,
     "options": [
        {"id": "write_description", "label": "Describe the accused", "action_type": "custom_input"},
        {"id": "skip", "label": "Skip", "action_type": "skip"},
     ]},
    
    {"key": "witnesses",           "label": "Witnesses",           "mandatory": False,
     "question": "Were there any witnesses?",
     "input_type": "select",
     "allow_skip": True,
     "allow_custom": True,
     "options": [
        {"id": "yes", "label": "Yes, there were witnesses", "action_type": "select"},
        {"id": "no", "label": "No, no witnesses", "action_type": "select"},
        {"id": "unsure", "label": "Not sure", "action_type": "select"},
        {"id": "custom", "label": "Write details", "action_type": "custom_input"},
        {"id": "skip", "label": "Skip", "action_type": "skip"},
     ]},
]

MANDATORY_KEYS = {f["key"] for f in FIR_FIELDS if f["mandatory"]}

# ─────────────────────────────────────────────────────────────────
KNOWN_STATIONS = {
    "Howrah Jn","Howrah Junction","Howrah","Sealdah","Bandel Jn","Bandel",
    "Burdwan","Barddhaman","Santragachi","Barrackpore","Naihati","Barasat",
    "Ranaghat","Krishnanagar","Kalyani","Kharagpur","Dum Dum","Dum Dum Jn","Shalimar",
}
KNOWN_TRAIN_PREFIXES = {"372","378","379","312","314","311","313","680","360"}

CRIME_TYPES = [
    "physical_assault","sexual_harassment","molestation","eve_teasing",
    "stalking","theft","robbery","chain_snatching","verbal_abuse","threat","voyeurism","rape","other",
]
SEVERITY_MAP = {
    "physical_assault":"HIGH","sexual_harassment":"HIGH","molestation":"HIGH",
    "eve_teasing":"MEDIUM","stalking":"HIGH","theft":"MEDIUM","robbery":"HIGH","chain_snatching":"HIGH",
    "verbal_abuse":"LOW","threat":"MEDIUM","voyeurism":"HIGH","rape":"CRITICAL","other":"MEDIUM",
}
FALLBACK_IPC = {
    "sexual_harassment":["IPC 354A / BNS 74","IPC 509"],
    "molestation":["IPC 354","IPC 354A / BNS 74"],
    "eve_teasing":["IPC 354","IPC 509"],
    "stalking":["IPC 354D"],
    "rape":["IPC 376","IPC 354"],
    "physical_assault":["IPC 351","IPC 352"],
    "theft":["IPC 379 / BNS 331","Railways Act S.145"],
    "robbery":["IPC 392 / BNS 309","IPC 397 / BNS 312","IPC 356"],
    "chain_snatching":["IPC 379 / BNS 331","IPC 356"],
    "verbal_abuse":["IPC 504","IPC 509"],
    "threat":["IPC 506"],
    "voyeurism":["IPC 354C"],
    "other":["Railways Act S.145"],
}
LANG_NAMES = {
    "en":"English","hi":"Hindi","bn":"Bengali","te":"Telugu",
    "ta":"Tamil","ur":"Urdu","mr":"Marathi","gu":"Gujarati",
}
HINGLISH_KEYWORDS = {
    "mujhe","kisi","train","mein","ne","dhakka","diya","galat","tarike","touch","kiya",
    "thi","tha","hai","hoon","aur","se","ka","ki","ko","woh","yeh","nahi","hoyeche",
    "korlo","amr","sathe","jabo","asche","dekhchi","station","coach","harassment","harrasment",
}

CRIME_TYPE_ALIASES = {
    # Keep only exact matches - no auto-replacement of generic terms
    "sexual harassment": "sexual_harassment",
    "sexual_harassment": "sexual_harassment",
    "molestation": "molestation",
    "eve teasing": "eve_teasing",
    "eve_teasing": "eve_teasing",
    "physical assault": "physical_assault",
    "physical_assault": "physical_assault",
    "chain snatching": "chain_snatching",
    "chain_snatching": "chain_snatching",
    "verbal abuse": "verbal_abuse",
    "verbal_abuse": "verbal_abuse",
    "robbery": "robbery",
    "robbed": "robbery",
    "mugging": "robbery",
    "loot": "robbery",
    "dacoity": "robbery",
}


def normalize_crime_type(value: str | None) -> str:
    """Normalize crime type without auto-mapping generic terms to specific ones."""
    if not value:
        return "other"
    
    normalized = str(value).strip().lower()
    
    # Check exact aliases first
    if normalized in CRIME_TYPE_ALIASES:
        return CRIME_TYPE_ALIASES[normalized]
    
    # Try replacing underscores/spaces
    normalized_underscore = normalized.replace(" ", "_")
    if normalized_underscore in CRIME_TYPE_ALIASES:
        return CRIME_TYPE_ALIASES[normalized_underscore]
    
    # Check if it's a valid crime type
    if normalized_underscore in CRIME_TYPES:
        return normalized_underscore
    
    # Generic terms like "harassment" without context should return "other"
    # to trigger user clarification via options
    return "other"


def _extract_with_regex(pattern: str, text: str, flags: int = re.IGNORECASE) -> str | None:
    match = re.search(pattern, text, flags)
    return match.group(1).strip() if match else None


def _detect_crime_type(text: str) -> str:
    """Detect crime type from text without auto-mapping generic terms like 'harassment'."""
    lowered = text.lower()
    
    keyword_map = [
        ("rape", ["rape"]),
        ("voyeurism", ["voyeur", "recording", "video", "filming"]),
        # Don't auto-map "harassment" - let user clarify what type
        ("sexual_harassment", ["sexual", "grope", "groped", "wrongly touch", "touched me", "inappropriately touch"]),
        ("molestation", ["molest", "grop"]),
        ("eve_teasing", ["eve teasing", "catcall", "whistl", "lewd", "staring"]),
        ("stalking", ["stalk", "followed", "following me"]),
        ("chain_snatching", ["chain snatch", "snatched my chain", "snatched necklace"]),
        ("robbery", ["robbery", "robbed", "loot", "looted", "mugging", "mugged", "dacoity", "forcefully took", "snatched and ran"]),
        ("theft", ["theft", "stole", "stolen", "pickpocket", "wallet", "phone stolen", "bag stolen"]),
        ("physical_assault", ["assault", "hit", "punch", "slap", "push", "dhakka", "beaten"]),
        ("threat", ["threat", "threaten", "kill", "extort", "intimidat"]),
        ("verbal_abuse", ["abuse", "abusive", "gaali", "insult", "swear"]),
    ]
    
    for crime_type, keywords in keyword_map:
        if any(keyword in lowered for keyword in keywords):
            return crime_type
    
    return "other"


def _heuristic_extract(original_text: str, english_text: str) -> dict:
    lowered = f"{original_text}\n{english_text}".lower()
    extracted: dict = {
        "crime_description": english_text.strip() or original_text.strip(),
        "crime_type": _detect_crime_type(lowered),
    }

    name = (
        _extract_with_regex(r"(?:my name is|i am|i'm)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3})", original_text, 0)
        or _extract_with_regex(r"(?:my name is|i am|i'm)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3})", english_text, 0)
        or _extract_with_regex(r"(?:my name is|i am|i'm)\s+([a-z]+(?:\s+[a-z]+){0,3})", english_text)
    )
    if name:
        extracted["complainant_name"] = " ".join(part.capitalize() for part in name.split())

    age = _extract_with_regex(r"(?:i am|i'm|age is|aged)\s+(\d{1,2})", lowered)
    if age:
        extracted["complainant_age"] = age

    phone = _extract_with_regex(r"(?:\+91[-\s]?)?(\d{10})", original_text)
    if phone:
        extracted["complainant_phone"] = phone

    train_number = _extract_with_regex(r"\b(\d{5})\b", original_text)
    if train_number:
        extracted["train_number"] = train_number

    time_value = _extract_with_regex(r"\b(\d{1,2}[:.]\d{2}\s*(?:am|pm)?)\b", lowered)
    if not time_value:
        time_value = _extract_with_regex(r"\b(\d{1,2}\s*(?:am|pm))\b", lowered)
    if time_value:
        extracted["incident_time"] = time_value.upper().replace(".", ":")

    if any(word in lowered for word in ["today", "aaj", "aj", "aaje"]):
        extracted["incident_date"] = "today"

    coach = (
        _extract_with_regex(r"(?:coach|compartment|bogie)\s+([A-Z]?\d{1,2}|general)\b", original_text, re.IGNORECASE)
        or _extract_with_regex(r"\b([A-Z]\d{1,2})\b", original_text, 0)
        or _extract_with_regex(r"\b(general)\b", original_text, re.IGNORECASE)
    )
    if coach and re.fullmatch(r"[A-Z]\d{1,2}|general", coach, re.IGNORECASE):
        extracted["coach"] = coach.upper()

    if any(word in lowered for word in ["female", "woman", "girl", "she", "her"]):
        extracted["complainant_gender"] = "Female"
    elif any(word in lowered for word in ["male", "man", "boy", "he", "him"]):
        extracted["complainant_gender"] = "Male"

    for station in KNOWN_STATIONS:
        if station.lower() in lowered:
            extracted.setdefault("incident_station", station)
            break

    station_match = _extract_with_regex(r"from\s+([A-Za-z ]+)\s+to\s+([A-Za-z ]+)", english_text)
    if station_match:
        extracted["incident_location"] = station_match

    return extracted


def _call_groq(messages: list[dict], max_tokens: int, temperature: float = 0.0) -> str:
    if not client:
        raise RuntimeError("Groq client is not configured")
    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
    )
    return response.choices[0].message.content.strip()

def is_romanized_indian(text: str) -> str | None:
    words = set(text.lower().split())
    matches = words & HINGLISH_KEYWORDS
    if len(matches) >= 2:
        bn_markers = {"hoyeche","korlo","amr","tumi","asche","dekhchi"}
        return "bn" if (matches & bn_markers) else "hi"
    return None

def detect_language(text: str) -> str:
    romanized = is_romanized_indian(text)
    if romanized:
        return romanized
    try:
        from langdetect import detect_langs
        langs = detect_langs(text)
        lang = langs[0].lang
        CORRECTIONS = {"id":"hi","ms":"hi","tl":"hi","cy":"hi","sw":"hi","af":"hi"}
        return CORRECTIONS.get(lang, lang)
    except Exception:
        return "en"

def translate_to_english(text: str, source_lang: str) -> str:
    if source_lang == "en":
        return text
    try:
        return GoogleTranslator(source=source_lang, target="en").translate(text)
    except Exception:
        return text


# ─────────────────────────────────────────────────────────────────
# AUTO-EXTRACTION — pull every possible field from the complaint
# ─────────────────────────────────────────────────────────────────
def auto_extract_from_complaint(english_text: str, original_text: str) -> dict:
    prompt = f"""You are an FIR assistant for Indian Railways police.
Extract ALL available information from this complaint for a First Information Report.
DO NOT ask for or extract Aadhaar number, PAN, or any sensitive ID documents.

IMPORTANT: For crime_type, ONLY return if the complaint explicitly describes the act:
- If user only says "harassment" without specifying the type → return "other"
- If user says "touched me" or "groped" → return "sexual_harassment"
- If user says "hit me" or "punched" → return "physical_assault"
- If user mentions specific crime acts → return that type
- NEVER auto-map generic "harassment" to "sexual_harassment"

COMPLAINT (English): {english_text}
ORIGINAL: {original_text}

Return ONLY valid JSON. Use null for anything not explicitly stated — never guess.

{{
  "complainant_name": null,
  "complainant_age": null,
  "complainant_gender": null,
  "complainant_phone": null,
  "complainant_address": null,
  "incident_date": null,
  "incident_time": "HH:MM in 24hr or null",
  "train_number": "5-digit if mentioned or null",
  "train_name": null,
  "coach": null,
  "incident_station": null,
  "incident_location": null,
  "crime_type": "one of: physical_assault/sexual_harassment/molestation/eve_teasing/stalking/theft/chain_snatching/verbal_abuse/threat/voyeurism/rape/other",
  "crime_description": "brief factual description",
  "accused_description": null,
  "witnesses": null,
  "items_stolen": null
}}

ONLY JSON. No explanation."""

    try:
        raw = _call_groq(
            [{"role": "user", "content": prompt}],
            max_tokens=700,
            temperature=0.0,
        )
        raw = re.sub(r"```json|```", "", raw).strip()
        extracted = json.loads(raw)
        heuristic = _heuristic_extract(original_text, english_text)
        extracted["crime_type"] = normalize_crime_type(extracted.get("crime_type"))
        for key, value in heuristic.items():
            current = extracted.get(key)
            if current is None or str(current).strip().lower() in ("", "null", "none"):
                extracted[key] = value
        if extracted.get("crime_type") == "other" and heuristic.get("crime_type"):
            extracted["crime_type"] = heuristic["crime_type"]
        return extracted
    except Exception as e:
        print(f"Auto-extract error: {e}")
        return _heuristic_extract(original_text, english_text)


# ─────────────────────────────────────────────────────────────────
# EXTRACT A SINGLE FIELD VALUE FROM USER'S REPLY
# ─────────────────────────────────────────────────────────────────
def extract_field_from_reply(field_key: str, user_reply: str, english_reply: str) -> str | None:
    prompt = f"""The user was asked for "{field_key}" to complete a police FIR form.
Their reply: "{english_reply}"
Original: "{user_reply}"

Extract the value for "{field_key}".
Rules:
- date → DD/MM/YYYY (if "today" → return "today")
- time → HH:MM 24hr
- phone → digits only
- gender → Male / Female / Other
- age → just the number
- train_number → digits only
- crime_type → ONLY return if explicitly mentioned. If user just says "harassment" without specifying type → return "other"
- If user said unknown/skip/none/don't know → return SKIPPED

Return ONLY the value. No JSON, no explanation."""

    try:
        val = _call_groq(
            [{"role": "user", "content": prompt}],
            max_tokens=60,
            temperature=0.0,
        )
        if val.upper() in {"NULL","NONE","N/A","NOT MENTIONED","NOT FOUND"}:
            return None
        return val
    except Exception:
        reply = english_reply.strip()
        lowered = reply.lower()
        if lowered in {"unknown", "skip", "skipped", "none", "don't know", "dont know", "not sure"}:
            return "SKIPPED"
        if field_key == "complainant_phone":
            digits = re.sub(r"\D", "", reply)
            return digits[-10:] if len(digits) >= 10 else reply
        if field_key == "complainant_age":
            match = re.search(r"\b(\d{1,2})\b", reply)
            return match.group(1) if match else reply
        if field_key == "complainant_gender":
            if any(word in lowered for word in ["female", "woman", "girl"]):
                return "Female"
            if any(word in lowered for word in ["male", "man", "boy"]):
                return "Male"
            if "other" in lowered:
                return "Other"
        if field_key == "train_number":
            match = re.search(r"\b(\d{5})\b", reply)
            return match.group(1) if match else reply
        if field_key == "crime_type":
            # Use _detect_crime_type for consistency
            return _detect_crime_type(lowered)
        return reply


# ─────────────────────────────────────────────────────────────────
def get_next_missing_mandatory(collected: dict) -> dict | None:
    for field in FIR_FIELDS:
        if not field["mandatory"]:
            continue
        val = collected.get(field["key"])
        # Skip fields that are set to SKIPPED or have a value
        if val is None or str(val).strip().lower() in ("", "null", "none"):
            return field
    return None

def get_missing_optional_fields(collected: dict) -> list:
    result = []
    for field in FIR_FIELDS:
        if field["mandatory"]:
            continue
        val = collected.get(field["key"])
        if val is None or str(val).strip().lower() in ("", "null", "none"):
            result.append(field)
    return result


# ─────────────────────────────────────────────────────────────────
# VALIDATION
# ─────────────────────────────────────────────────────────────────
def validate_collected(data: dict) -> dict:
    data["crime_type"] = normalize_crime_type(data.get("crime_type"))

    # Date
    d = str(data.get("incident_date", ""))
    if d.lower() == "today":
        data["incident_date"] = datetime.now().strftime("%d/%m/%Y")

    # Time — normalize to HH:MM
    t = str(data.get("incident_time", ""))
    if t and t.lower() not in ("null", "none", "not specified"):
        for fmt in ("%H:%M", "%I:%M %p", "%I:%M%p", "%I %p", "%H.%M"):
            try:
                data["incident_time"] = datetime.strptime(t.strip().upper(), fmt).strftime("%H:%M")
                break
            except Exception:
                continue

    # Gender normalize
    g = str(data.get("complainant_gender", "")).lower()
    if any(w in g for w in ["female","woman","girl"]):
        data["complainant_gender"] = "Female"
    elif any(w in g for w in ["male","man","boy"]):
        data["complainant_gender"] = "Male"

    # Station fuzzy match
    station = str(data.get("incident_station", ""))
    if station and station.lower() not in ("null","none",""):
        for known in KNOWN_STATIONS:
            if known.lower() in station.lower() or station.lower() in known.lower():
                data["incident_station"] = known
                break

    return data


# ─────────────────────────────────────────────────────────────────
# LEGAL SECTIONS
# ─────────────────────────────────────────────────────────────────
def get_legal_sections(crime_type: str, english_text: str = "") -> list:
    try:
        try:
            from .rag_setup import search_legal_rag
        except ImportError:
            from rag_setup import search_legal_rag
        results = search_legal_rag(english_text, crime_type, n_results=3)
        sections = [r["section"] for r in results if r.get("section")]
        if sections:
            return sections
    except Exception:
        pass
    return FALLBACK_IPC.get(crime_type, FALLBACK_IPC["other"])

def route_authority(crime_type: str, severity: str) -> dict:
    if crime_type == "rape":
        return {"authority":"GRP + RPF + Women's Cell","contact":"100/1091/9836100333","status":"URGENT"}
    if crime_type in ["sexual_harassment","molestation","eve_teasing","stalking","voyeurism"]:
        return {"authority":"GRP + Women's Helpline","contact":"1091/9836100333","status":"Forwarded to GRP"}
    if crime_type in ["robbery"]:
        return {"authority":"GRP + RPF","contact":"100/9836100333/182","status":"URGENT — Robbery Reported"}
    if crime_type in ["theft","chain_snatching"]:
        return {"authority":"GRP + RPF","contact":"9836100333/182","status":"Registered"}
    if severity == "CRITICAL":
        return {"authority":"GRP Emergency","contact":"100/9836100333","status":"CRITICAL"}
    return {"authority":"GRP (Govt. Railway Police)","contact":"9836100333","status":"Registered"}


# ═══════════════════════════════════════════════════════════════════
# FIR SESSION — conversational state machine
# ═══════════════════════════════════════════════════════════════════
class FIRSession:
    """
    Stateful session for one FIR complaint conversation.

    Flow:
        session = FIRSession()
        r = session.handle_message("I was harassed in train 37211 at 3pm today")
        # → {"status":"asking", "message":"What is your full name?", ...}
        r = session.handle_message("Priya Sharma")
        # → {"status":"asking", "message":"What is your age?", ...}
        ...
        r = session.handle_message("...")
        # → {"status":"complete", "fir_data":{...}}
    """

    def __init__(self):
        self.collected: dict = {}
        self.current_field: dict | None = None
        self.phase: str = "initial"       # initial | mandatory | optional | complete
        self.language: str = "en"
        self.english_text: str = ""
        self.optional_queue: list = []

    def _process_option_selection(self, field_key: str, option_id: str) -> str | None:
        """Process a user's selection from predefined options."""
        # Train number processing
        if field_key == "train_number":
            if option_id == "skip_train":
                return "SKIPPED"
            elif option_id == "write_train":
                return None  # User will provide manual input next
            return None
        
        # Date processing
        if field_key == "incident_date":
            if option_id == "today":
                return datetime.now().strftime("%d/%m/%Y")
            elif option_id == "yesterday":
                return (datetime.now() - timedelta(days=1)).strftime("%d/%m/%Y")
            elif option_id == "2_days_ago":
                return (datetime.now() - timedelta(days=2)).strftime("%d/%m/%Y")
            elif option_id == "1_week_ago":
                return (datetime.now() - timedelta(days=7)).strftime("%d/%m/%Y")
            return None  # "other_date" requires manual input
        
        # Time processing
        if field_key == "incident_time":
            time_map = {
                "6-8am": "07:00",
                "8-12pm": "10:00",
                "12-2pm": "14:00",
                "2-6pm": "16:00",
                "6-9pm": "19:00",
                "9pm-12am": "22:00",
                "12am-6am": "03:00",
            }
            return time_map.get(option_id)  # "exact_time" requires manual input
        
        # Station processing
        if field_key == "incident_station":
            station_map = {
                "howrah": "Howrah Jn",
                "sealdah": "Sealdah",
                "bandel": "Bandel Jn",
                "burdwan": "Burdwan",
                "santragachi": "Santragachi",
                "barrackpore": "Barrackpore",
                "naihati": "Naihati",
                "barasat": "Barasat",
            }
            return station_map.get(option_id)  # "other_station" requires manual input
        
        # Age processing
        if field_key == "complainant_age":
            age_map = {
                "below_18": "Under 18",
                "18_30": "18-30",
                "30_50": "30-50",
                "above_50": "Above 50",
            }
            if option_id in age_map:
                return age_map[option_id]
            return "SKIPPED" if option_id == "skip" else None
        
        # Gender processing
        if field_key == "complainant_gender":
            gender_map = {
                "male": "Male",
                "female": "Female",
                "other": "Other",
                "prefer_not": "Prefer not to say",
            }
            if option_id in gender_map:
                return gender_map[option_id]
            return "SKIPPED" if option_id == "skip" else None
        
        # Coach processing
        if field_key == "coach":
            coach_map = {
                "s1_s5": "S1-S5",
                "s6_s10": "S6-S10",
                "a1_a5": "A1-A5",
                "b1_b5": "B1-B5",
                "general": "General",
                "dont_know": "Unknown",
            }
            if option_id in coach_map:
                return coach_map[option_id]
            return "SKIPPED" if option_id == "skip" else None
        
        # Witnesses processing
        if field_key == "witnesses":
            witnesses_map = {
                "yes": "Yes, witnesses present",
                "no": "No witnesses",
                "unsure": "Not sure",
            }
            if option_id in witnesses_map:
                return witnesses_map[option_id]
            return "SKIPPED" if option_id == "skip" else None
        
        # Crime type processing
        if field_key == "crime_type":
            if option_id in CRIME_TYPES:
                return option_id
        
        return None

    def handle_message(self, user_message: str) -> dict:
        try:
            lang = detect_language(user_message)
            english = translate_to_english(user_message, lang)

            # ── PHASE: initial ──────────────────────────────────────────
            if self.phase == "initial":
                # Out-of-context check — only handle railway crime/complaint topics
                if not self._is_railway_complaint(english, user_message):
                    return {
                        "status": "rejected",
                        "message": (
                            "🚫 I'm NischaySathi — I can only help with **railway crime complaints** "
                            "(theft, harassment, assault, robbery, etc. on Indian trains/stations).\n\n"
                            "Please describe a railway incident and I'll help you file an FIR."
                        ),
                        "collected": {},
                    }

                self.language = lang
                self.english_text = english

                extracted = auto_extract_from_complaint(english, user_message)

                # Merge non-null values
                for k, v in extracted.items():
                    if v is not None and str(v).strip().lower() not in ("null","none",""):
                        self.collected[k] = v

                # Handle "today"
                if not self.collected.get("incident_date"):
                    if any(w in user_message.lower() for w in ["today","aaj","aaje"]):
                        self.collected["incident_date"] = datetime.now().strftime("%d/%m/%Y")

                summary = self._extraction_summary()
                self.phase = "mandatory"
                return self._ask_next(summary=summary)

            # ── PHASE: mandatory ────────────────────────────────────────
            elif self.phase == "mandatory":
                if self.current_field:
                    field_key = self.current_field["key"]
                    
                    # Check if user selected from options
                    option_value = None
                    for option in self.current_field.get("options", []):
                        if user_message.strip().lower() == option["id"].lower() or user_message.strip().lower() == option["label"].lower():
                            option_value = self._process_option_selection(field_key, option["id"])
                            break
                    
                    if option_value is not None:
                        # Save the value (including "SKIPPED")
                        self.collected[field_key] = option_value
                    else:
                        # User provided free text or other input
                        val = extract_field_from_reply(field_key, user_message, english)
                        if val:
                            self.collected[field_key] = val
                
                return self._ask_next()

            # ── PHASE: optional ─────────────────────────────────────────
            elif self.phase == "optional":
                if self.current_field:
                    field_key = self.current_field["key"]
                    
                    # Check if user selected from options
                    option_value = None
                    for option in self.current_field.get("options", []):
                        if user_message.strip().lower() == option["id"].lower() or user_message.strip().lower() == option["label"].lower():
                            option_value = self._process_option_selection(field_key, option["id"])
                            break
                    
                    if option_value is not None:
                        # Save the value (including "SKIPPED")
                        self.collected[field_key] = option_value
                    else:
                        # User provided free text
                        val = extract_field_from_reply(field_key, user_message, english)
                        if val:
                            self.collected[field_key] = val

                if self.optional_queue:
                    self.current_field = self.optional_queue.pop(0)
                    field = self.current_field
                    options = field.get("options", [])
                    return {
                        "status": "asking",
                        "message": field["question"],
                        "field": field["key"],
                        "options": options if options else None,
                        "collected": self.collected,
                    }
                return self._finalize()

            return self._finalize()
        
        except Exception as e:
            print(f"Error in handle_message: {e}")
            return {
                "status": "error",
                "message": f"Sorry, I encountered an issue processing your message. Please try again. Error: {str(e)[:100]}",
                "collected": self.collected,
            }

    @staticmethod
    def _is_railway_complaint(english_text: str, original_text: str) -> bool:
        """
        Check if user message is related to railway safety/complaints.
        Uses Groq for smart detection instead of rigid keyword matching.
        Returns True for: complaints, safety questions, railway incidents, legal rights queries.
        Returns False for: completely unrelated topics (cooking, coding, movies, etc.)
        """
        combined = f"{english_text} {original_text}".lower()

        # Quick pass — obvious railway/crime keywords
        railway_keywords = [
            "train", "station", "railway", "rail", "platform", "coach", "compartment", "local",
            "metro", "emu", "tte", "tc", "ticket", "grp", "rpf", "bogie", "bogey",
            "sealdah", "howrah", "barasat", "kolkata", "suburban", "express", "fast",
            "pnr", "reservation", "berth", "luggage",
        ]
        crime_keywords = [
            "stole", "stolen", "theft", "rob", "robbed", "robbery", "snatch", "snatched",
            "harass", "harassment", "assault", "assaulted", "molest", "molestation",
            "grope", "groped", "touch", "touched inappropriately", "sexual",
            "eve teasing", "stalking", "stalk", "followed", "following",
            "pickpocket", "wallet", "phone", "bag", "chain", "necklace",
            "abuse", "abused", "verbal", "threaten", "threatened", "push", "pushed",
            "punch", "punched", "hit", "attack", "attacked", "fight",
            "rape", "voyeur", "recording", "filming", "catcall",
            "scared", "afraid", "fear", "danger", "unsafe", "help",
            "fir", "complaint", "report", "police", "file", "incident",
            "rights", "law", "legal", "compensation", "safety",
        ]

        has_railway = any(k in combined for k in railway_keywords)
        has_crime = any(k in combined for k in crime_keywords)

        # If either railway or crime keywords found — it's likely relevant
        if has_railway or has_crime:
            return True

        # Borderline case — use Groq to classify
        try:
            prompt = f"""Classify this message: Is it related to ANY of these topics?
- Railway/train safety or incidents
- Crime reporting or complaints
- Legal rights as a traveler
- Police, FIR, or complaint procedures
- Women's safety during travel
- Emergency situations during travel

Message: "{english_text}"

Reply with ONLY "YES" or "NO". Nothing else."""

            result = _call_groq(
                [{"role": "user", "content": prompt}],
                max_tokens=5,
                temperature=0.0,
            )
            return "YES" in result.upper()
        except Exception:
            # If Groq fails, be lenient — allow the message through
            return True

    def _extract_crime_type(self, user_reply: str, english_reply: str) -> str:
        """Extract crime type from user's response with better handling of ambiguous terms like 'harassment'."""
        lowered = english_reply.lower()
        
        # Check if user selected from options (using option IDs)
        for crime_type in CRIME_TYPES:
            if crime_type in lowered.replace("_", " ") or lowered == crime_type or lowered in crime_type:
                return crime_type
        
        # Check for specific crime keywords (without auto-mapping generic terms)
        keyword_checks = [
            ("rape", ["rape"]),
            ("voyeurism", ["voyeur", "recording", "video", "filming"]),
            ("sexual_harassment", ["sexual", "grope", "groped", "wrongly touch", "inappropriate touch"]),
            ("molestation", ["molest", "grop"]),
            ("eve_teasing", ["eve teasing", "catcall", "whistl", "lewd", "staring"]),
            ("stalking", ["stalk", "followed", "following"]),
            ("chain_snatching", ["chain snatch", "snatched chain", "snatched necklace"]),
            ("robbery", ["robbery", "robbed", "loot", "looted", "mugging", "mugged", "dacoity", "forcefully took"]),
            ("theft", ["theft", "stole", "stolen", "pickpocket", "wallet steal", "phone steal", "bag steal"]),
            ("physical_assault", ["assault", "hit", "punch", "slap", "push", "beating", "beaten"]),
            ("threat", ["threat", "threaten", "kill", "extort", "intimidat"]),
            ("verbal_abuse", ["abuse", "swear", "curse", "insult"]),
        ]
        
        for crime_type, keywords in keyword_checks:
            if any(kw in lowered for kw in keywords):
                return crime_type
        
        # Generic term like "harassment" - return "other" to ask user to clarify
        if "harassment" in lowered or "harass" in lowered:
            return "other"  # Will trigger option selection
        
        return "other"

    def _ask_next(self, summary: str = "") -> dict:
        """Check for next missing mandatory field, else move to optional."""
        next_field = get_next_missing_mandatory(self.collected)
        if next_field:
            self.current_field = next_field
            
            msg = (summary + "\n\n" if summary else "") + next_field["question"]
            options = next_field.get("options", [])
            
            return {
                "status": "asking",
                "extracted_summary": summary,
                "message": msg,
                "field": next_field["key"],
                "options": options if options else None,
                "ui_hint": next_field.get("input_type", "text"),
                "allow_custom_input": next_field.get("allow_custom", False),
                "allow_skip": next_field.get("allow_skip", next_field.get("mandatory") == False),
                "collected": self.collected,
            }

        # All mandatory filled — move to optional
        self.phase = "optional"
        optionals = get_missing_optional_fields(self.collected)
        if optionals:
            self.optional_queue = optionals[1:]
            self.current_field = optionals[0]
            intro = (summary + "\n\n" if summary else "")
            intro += "✅ Mandatory details collected! A few optional details to strengthen your FIR:\n\n"
            intro += optionals[0]["question"]
            options = optionals[0].get("options", [])
            return {
                "status": "asking",
                "extracted_summary": summary,
                "message": intro,
                "field": optionals[0]["key"],
                "options": options if options else None,
                "ui_hint": optionals[0].get("input_type", "text"),
                "allow_custom_input": optionals[0].get("allow_custom", False),
                "allow_skip": True,
                "collected": self.collected,
            }
        return self._finalize(summary)

    def _finalize(self, summary: str = "") -> dict:
        self.phase = "complete"
        self.collected = validate_collected(self.collected)

        crime_type = str(self.collected.get("crime_type","other")).lower().replace(" ","_")
        crime_type = normalize_crime_type(crime_type)

        severity = SEVERITY_MAP.get(crime_type, "MEDIUM")
        ipc_sections = get_legal_sections(crime_type, self.english_text)
        routing = route_authority(crime_type, severity)

        now = datetime.now()
        fir_number = f"GRP/HWH/{now.strftime('%Y/%m%d')}/{now.strftime('%H%M%S')}"

        accused_desc = self.collected.get("accused_description") or "Description not available"

        fir_data = {
            "fir_number":           fir_number,
            "date":                 now.strftime("%d/%m/%Y"),
            "time":                 now.strftime("%H:%M"),
            "ps_name":              "GRP Howrah Junction",
            "complainant_name":     self.collected.get("complainant_name",""),
            "complainant_age":      str(self.collected.get("complainant_age","")),
            "complainant_gender":   self.collected.get("complainant_gender",""),
            "complainant_phone":    self.collected.get("complainant_phone",""),
            "complainant_address":  self.collected.get("complainant_address","Not provided"),
            "incident_date":        self.collected.get("incident_date") or now.strftime("%d/%m/%Y"),
            "incident_time":        self.collected.get("incident_time","Not specified"),
            "incident_location":    self.collected.get("incident_location") or self.collected.get("incident_station","Not specified"),
            "incident_station":     self.collected.get("incident_station",""),
            "train_number":         self.collected.get("train_number","Not specified"),
            "train_name":           self.collected.get("train_name",""),
            "coach":                self.collected.get("coach","Not specified"),
            "seat":                 self.collected.get("seat","Not specified"),
            "crime_type":           crime_type.replace("_"," ").title(),
            "ipc_sections":         ipc_sections,
            "severity":             severity,
            "description":          self.collected.get("crime_description") or self.english_text,
            "accused_description":  accused_desc,
            "items_stolen":         self.collected.get("items_stolen","Not applicable"),
            "witnesses":            self.collected.get("witnesses","None reported"),
            "routing":              routing,
            "officer_name":         "",
            "officer_rank":         "Sub-Inspector",
            "officer_badge":        "GRP/HWH/SI/___",
            "source_language":      LANG_NAMES.get(self.language, self.language.upper()),
            "ml_crime_type":        crime_type,
            "classification_conf":  "auto",
        }

        return {
            "status":   "complete",
            "message":  "✅ All details collected. Generating your FIR now...",
            "fir_data": fir_data,
        }

    def _extraction_summary(self) -> str:
        if not self.collected:
            return ""
        lines = ["✅ I detected the following from your complaint:\n"]
        show = ["crime_type","incident_time","incident_date","train_number","coach","incident_station"]
        labels = {f["key"]: f["label"] for f in FIR_FIELDS}
        for k in show:
            v = self.collected.get(k)
            if v and str(v).lower() not in ("null","none",""):
                label = labels.get(k, k.replace("_"," ").title())
                display = normalize_crime_type(v).replace("_"," ").title() if k == "crime_type" else str(v)
                lines.append(f"  • {label}: {display}")
        return "\n".join(lines) if len(lines) > 1 else ""

    def is_complete(self) -> bool:
        return self.phase == "complete"

    @staticmethod
    def _is_railway_complaint(english_text: str, original_text: str) -> bool:
        """Check if the message is about a railway/train crime or complaint."""
        combined = f"{english_text} {original_text}".lower()
        # Railway context words
        rail_words = {
            "train", "station", "railway", "rail", "coach", "compartment",
            "platform", "bogie", "local", "express", "metro", "grp", "rpf",
            "howrah", "sealdah", "kolkata", "emu", "commuter", "suburban",
            "ticket", "tc", "tte", "pantry", "berth", "seat",
        }
        # Crime context words
        crime_words = {
            "stole", "stolen", "theft", "rob", "robbed", "robbery", "snatch",
            "harass", "harassment", "molest", "assault", "attack", "hit",
            "threat", "abuse", "stalk", "follow", "touch", "grope", "groped",
            "eve", "teasing", "rape", "pickpocket", "loot", "chain",
            "complaint", "fir", "report", "police", "incident", "crime",
            "help", "danger", "scared", "afraid", "hurt", "injured",
            "phone", "wallet", "bag", "purse", "money", "jewel",
            "pushed", "punched", "slapped", "beaten", "kicked",
            # Hindi/Bengali keywords
            "chori", "lut", "maar", "peet", "dhamki", "gandi",
            "chhera", "churi", "mara", "harrasment",
        }
        words = set(combined.split())
        has_rail = bool(words & rail_words)
        has_crime = bool(words & crime_words)
        # Accept if EITHER rail context OR crime context is present
        # (user might say "someone stole my wallet" without mentioning "train")
        return has_rail or has_crime


# ─────────────────────────────────────────────────────────────────
# BACKWARD-COMPATIBLE FUNCTION
# ─────────────────────────────────────────────────────────────────
def process_complaint(complaint_text: str, complainant: dict = None, fir_number: str = None) -> dict:
    """Legacy single-call interface for fir_endpoint.py compatibility."""
    session = FIRSession()
    # Pre-fill from complainant dict if provided
    for k, v in (complainant or {}).items():
        if v:
            session.collected[f"complainant_{k}"] = v
    session.handle_message(complaint_text)
    result = session._finalize()
    fir = result.get("fir_data", {})
    if fir_number:
        fir["fir_number"] = fir_number
    return fir