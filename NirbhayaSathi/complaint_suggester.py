"""
Nirbhaya Sathi — complaint_suggester.py
Suggests multiple complaint categories and options based on user description.
Uses LLM to understand the complaint and present options.
"""

import json
import os
import re
from groq import Groq
from dotenv import load_dotenv

load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

CRIME_OPTIONS = {
    "physical_assault": {
        "label": "Physical Assault",
        "description": "Pushing, hitting, punching or violent physical contact",
        "severity": "HIGH",
        "examples": ["pushed me on platform", "hit on the head", "physical fight"],
    },
    "sexual_harassment": {
        "label": "Sexual Harassment",
        "description": "Unwanted sexual advances, comments or physical contact of sexual nature",
        "severity": "HIGH",
        "examples": ["inappropriate touching", "vulgar comments", "indecent exposure"],
    },
    "molestation": {
        "label": "Molestation",
        "description": "Unwanted physical contact of a sexual nature",
        "severity": "HIGH",
        "examples": ["inappropriate touch", "groping", "non-consensual contact"],
    },
    "eve_teasing": {
        "label": "Eve Teasing / Catcalling",
        "description": "Whistling, catcalls, staring, following or making lewd gestures",
        "severity": "MEDIUM",
        "examples": ["whistled at me", "following me", "lewd comments"],
    },
    "stalking": {
        "label": "Stalking",
        "description": "Repeated unwanted following, surveillance or contact",
        "severity": "HIGH",
        "examples": ["followed me off train", "repeated messages", "appearing at my stops"],
    },
    "verbal_abuse": {
        "label": "Verbal Abuse",
        "description": "Abusive language, insults, threats without physical contact",
        "severity": "LOW",
        "examples": ["abusive language", "insults", "threatening words"],
    },
    "theft": {
        "label": "Theft / Pickpocketing",
        "description": "Stolen money, phone, bag or other valuables",
        "severity": "MEDIUM",
        "examples": ["stole my wallet", "pickpocketed", "missing phone"],
    },
    "chain_snatching": {
        "label": "Chain/Jewelry Snatching",
        "description": "Forcibly taken jewelry, chain, watch or accessories",
        "severity": "HIGH",
        "examples": ["snatched my chain", "forcibly took bracelet", "grabbed necklace"],
    },
    "threat": {
        "label": "Threats / Intimidation",
        "description": "Verbal threats, intimidation or extortion attempts",
        "severity": "MEDIUM",
        "examples": ["threatened me", "extortion attempt", "intimidation"],
    },
    "robbery": {
        "label": "Robbery / Mugging",
        "description": "Forcibly taken belongings with violence or threat of violence",
        "severity": "HIGH",
        "examples": ["someone robbed me", "mugged on train", "forcefully took my phone and wallet"],
    },
}


def _normalize_category(value: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "_", (value or "").strip().lower()).strip("_")
    aliases = {
        "physicalassault": "physical_assault",
        "physical_assault": "physical_assault",
        "sexualharassment": "sexual_harassment",
        "sexual_harassment": "sexual_harassment",
        "eve_teasing_catcalling": "eve_teasing",
        "eveteasing": "eve_teasing",
        "theft_pickpocketing": "theft",
        "pickpocketing": "theft",
        "chain_jewelry_snatching": "chain_snatching",
        "threats_intimidation": "threat",
        "threats": "threat",
    }
    return aliases.get(normalized, normalized)


def _normalize_suggestion_payload(data: dict) -> dict:
    payload = dict(data)
    payload["primary_category"] = _normalize_category(payload.get("primary_category", "other")) or "other"
    alternatives = []
    for alt in payload.get("alternatives", []):
        normalized = dict(alt)
        normalized["category"] = _normalize_category(alt.get("category", ""))
        if normalized["category"]:
            alternatives.append(normalized)
    payload["alternatives"] = alternatives
    payload["severity"] = str(payload.get("severity", "MEDIUM")).upper()
    return payload


def _heuristic_suggestion(complaint_text: str) -> dict:
    lowered = complaint_text.lower()
    ranked = []
    rules = [
        ("sexual_harassment", ["harass", "inappropriate", "touch", "grop", "sexual"], "The complaint describes unwanted sexual conduct or touching.", "HIGH"),
        ("molestation", ["molest", "grop", "grabbed me"], "The complaint suggests non-consensual physical contact.", "HIGH"),
        ("physical_assault", ["push", "hit", "slap", "punch", "assault", "dhakka"], "The complaint includes violent physical contact.", "HIGH"),
        ("theft", ["stole", "stolen", "wallet", "phone", "bag", "pickpocket"], "The complaint indicates loss of belongings through theft.", "MEDIUM"),
        ("chain_snatching", ["chain", "necklace", "snatch"], "The complaint indicates forcible snatching of jewelry or valuables.", "HIGH"),
        ("stalking", ["stalk", "followed", "following"], "The complaint indicates repeated following or surveillance.", "HIGH"),
        ("eve_teasing", ["catcall", "whistle", "staring", "lewd"], "The complaint indicates verbal or gestural harassment.", "MEDIUM"),
        ("threat", ["threat", "kill", "intimidat", "extort"], "The complaint includes threats or intimidation.", "MEDIUM"),
        ("verbal_abuse", ["abuse", "insult", "gaali", "swear"], "The complaint is centered on abusive language.", "LOW"),
        ("robbery", ["robbery", "robbed", "loot", "looted", "mugging", "mugged", "dacoity", "forcefully took"], "The complaint describes being forcibly robbed.", "HIGH"),
    ]
    for crime_type, keywords, reasoning, severity in rules:
        score = sum(1 for keyword in keywords if keyword in lowered)
        if score:
            ranked.append((score, crime_type, reasoning, severity))

    ranked.sort(reverse=True)
    if not ranked:
        return {
            "primary_category": "other",
            "confidence": 0.5,
            "reasoning": "No specific category matched strongly, so this is treated as a general complaint.",
            "alternatives": [],
            "severity": "MEDIUM",
            "immediate_action": "Please continue with the FIR flow and provide exact incident details.",
        }

    primary_score, primary_category, reasoning, severity = ranked[0]
    alternatives = []
    for score, crime_type, alt_reasoning, _severity in ranked[1:3]:
        alternatives.append({
            "category": crime_type,
            "confidence": min(0.4 + (score * 0.15), 0.89),
            "reasoning": alt_reasoning,
        })

    return {
        "primary_category": primary_category,
        "confidence": min(0.55 + (primary_score * 0.12), 0.95),
        "reasoning": reasoning,
        "alternatives": alternatives,
        "severity": severity,
        "immediate_action": "Stay in a safe area, contact GRP if needed, and continue the complaint flow.",
    }


def _call_groq(prompt: str) -> str:
    if not client:
        raise RuntimeError("Groq client is not configured")
    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
        max_tokens=500,
    )
    return response.choices[0].message.content.strip()

def suggest_complaint_categories(complaint_text: str) -> dict:
    """
    Analyzes complaint and suggests relevant crime categories.
    Returns list of options with confidence scores.
    """
    prompt = f"""You are an Indian Railways safety consultant. Analyze this passenger message and suggest the most relevant categories.
If it is a crime or safety incident, select the appropriate crime type. 
If it is a general question, info request, or non-criminal issue (like lost item without theft, or asking for help), use "general_inquiry".

MESSAGE: {complaint_text}

Available categories:
1. Physical Assault - pushing, hitting, violent contact
2. Sexual Harassment - unwanted sexual advances/comments/contact
3. Molestation - non-consensual physical contact of sexual nature
4. Eve Teasing - catcalling, whistling, staring, lewd gestures
5. Stalking - repeated following or surveillance
6. Verbal Abuse - abusive language, insults
7. Theft/Pickpocketing - stolen valuables
8. Chain Snatching - forcibly taken jewelry
9. Threats/Intimidation - verbal threats or extortion
10. General Inquiry - questions about rights, safety tips, asking for help, general non-crime issues.

Return ONLY valid JSON (no markdown, no explanation):
{{
  "primary_category": "crime_type_name_or_general_inquiry",
  "confidence": 0.95,
  "reasoning": "why this fits",
  "alternatives": [
    {{"category": "alt_type", "confidence": 0.70, "reasoning": "why this might also fit"}}
  ],
  "severity": "LOW/MEDIUM/HIGH/CRITICAL",
  "immediate_action": "brief recommendation"
}}"""

    try:
        raw = _call_groq(prompt)
        # Remove markdown code blocks if present
        raw = raw.replace("```json", "").replace("```", "").strip()
        result = json.loads(raw)
        return _normalize_suggestion_payload(result)
    except Exception as e:
        print(f"Suggestion error: {e}")
        return _heuristic_suggestion(complaint_text)

def get_suggestion_options(primary: str, alternatives: list = None) -> list[dict]:
    """
    Format suggestions into user-friendly options for selection.
    Returns list of dicts with label, description, crime_type for each option.
    """
    options = []
    
    # Add primary option
    if primary in CRIME_OPTIONS:
        opt = CRIME_OPTIONS[primary]
        options.append({
            "id": primary,
            "label": opt["label"],
            "description": opt["description"],
            "severity": opt["severity"],
            "type": "primary",
        })
    
    # Add alternatives
    if alternatives:
        for alt in alternatives:
            crime_type = alt.get("category", "")
            if crime_type in CRIME_OPTIONS:
                opt = CRIME_OPTIONS[crime_type]
                options.append({
                    "id": crime_type,
                    "label": opt["label"],
                    "description": opt["description"],
                    "severity": opt["severity"],
                    "type": "alternative",
                    "confidence": alt.get("confidence", 0.5),
                })
    
    # Always add "Other" option
    if len(options) < 5:
        options.append({
            "id": "other",
            "label": "Other",
            "description": "My issue doesn't fit above categories",
            "severity": "MEDIUM",
            "type": "other",
        })
    
    return options

def generate_guided_response(suggestion_data: dict) -> str:
    """
    Generate a friendly multi-option prompt for the user.
    """
    primary = suggestion_data.get("primary_category", "other")
    severity = suggestion_data.get("severity", "MEDIUM")
    options = get_suggestion_options(primary, suggestion_data.get("alternatives", []))
    
    severity_emoji = {
        "CRITICAL": "🚨",
        "HIGH": "⚠",
        "MEDIUM": "⚡",
        "LOW": "ℹ",
    }.get(severity, "📋")
    
    # Build response
    lines = [
        f"{severity_emoji} I understand you experienced a concerning incident.",
        "",
        "Could you confirm which best describes what happened?",
        "",
    ]
    
    for i, opt in enumerate(options, 1):
        severity_tag = opt.get("severity", "")
        if opt.get("type") == "primary":
            lines.append(f"**{i}. {opt['label']}** ⭐ (Primary suggestion)")
        else:
            lines.append(f"**{i}. {opt['label']}**")
        lines.append(f"   {opt['description']}")
        if opt.get("confidence"):
            lines.append(f"   Confidence: {opt['confidence']*100:.0f}%")
        lines.append("")
    
    lines.append("Reply with the number (1-5) of the option that fits best.")
    lines.append(f"(Or reply with your own description if different)")
    
    return "\n".join(lines)

def additional_resources(complaint_type: str, location: str = "Kolkata") -> dict:
    """
    Provide relevant resources based on complaint type.
    """
    base_resources = {
        "helpline_numbers": {
            "women_helpline": "1091 (Railway Women's Helpline)",
            "general_helpline": "100 (Police Emergency)",
            "grp_control": "022-22694727 (GRP Control, Howrah)",
            "rpf_control": "182 (RPF Helpline)",
            "complaint_portal": "pgportal.gov.in (CPGRAMS)",
        },
        "nearby_stations": [
            "Howrah Junction Police Station",
            "Sealdah Railway Police",
            "Dum Dum Junction Police",
            "Barrackpore Railway Police",
        ],
    }
    
    sex_crime_focus = complaint_type in [
        "sexual_harassment", "molestation", "eve_teasing", "stalking", "voyeurism"
    ]
    
    if sex_crime_focus:
        base_resources["women_safety"] = {
            "safe_coaches": "Board only in the yellow marked women-only coaches (usually coach B1, B2, B3)",
            "nearby_passengers": "Move to a more crowded coach if harassed",
            "emergency_button": "Pull emergency alarm box if in immediate danger",
            "ticket_inspector": "Alert the Ticket Collector (TC) or TTE on board",
            "cctv": "Most trains have CCTV — incident will be recorded",
            "legal_rights": "You have right to compensation under Railways Act, 2016",
        }
    
    return base_resources
