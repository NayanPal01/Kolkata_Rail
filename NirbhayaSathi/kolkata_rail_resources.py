"""
Nirbhaya Sathi — kolkata_rail_resources.py
Kolkata railway police contacts, nearby stations, helplines, compensation info.
"""

KOLKATA_RAIL_CONTACTS = {
    "primary_authority": {
        "name": "Government Railway Police (GRP)",
        "headquarters": "GRP Howrah Junction, Kolkata",
        "main_number": "022-22694727",
        "emergency": "100",
        "sms_alert": "9836100333",
        "jurisdiction": "All Kolkata coastal suburban trains",
    },
    "women_specific": {
        "all_india_womens_helpline": "1091",
        "grp_womens_cell": "022-22694727 Ext. 105",
        "24x7_support": "Available",
        "filing_complaint": "No charges for filing complaint",
    },
    "alternative_authorities": [
        {
            "name": "Railway Ticket Inspector (TTE)",
            "when": "Immediately while on train",
            "contact": "Alert any crew member",
        },
        {
            "name": "RPF (Railway Protection Force)",
            "contact": "182 or station RPF office",
            "when": "At railway station",
        },
        {
            "name": "CPGRAMS (Centralized Public Grievance Redress)",
            "portal": "pgportal.gov.in",
            "filing_time": "15-30 days for response",
        },
    ],
}

KOLKATA_RAILWAY_POLICE_STATIONS = [
    {
        "name": "GRP Howrah Junction",
        "location": "Howrah Junction Station, Kolkata",
        "phone": "022-22694727",
        "coordinates": "22.5941° N, 88.2790° E",
        "distance_from_platform": "Platform 1, Ground Floor",
        "is_24x7": True,
        "services": ["FIR filing", "Complaint registration", "Lost & Found"],
    },
    {
        "name": "GRP Sealdah Station",
        "location": "Sealdah Railway Station, Kolkata",
        "phone": "033-22348561",
        "coordinates": "22.5646° N, 88.3628° E",
        "distance_from_platform": "Near Main Entrance",
        "is_24x7": True,
        "services": ["FIR filing", "Security escort", "Complaint registration"],
    },
    {
        "name": "GRP Dum Dum Junction",
        "location": "Dum Dum Railway Junction, Kolkata",
        "phone": "033-25589877",
        "coordinates": "22.6378° N, 88.4428° E",
        "distance_from_platform": "Station Building",
        "is_24x7": True,
        "services": ["FIR filing", "Complaint registration"],
    },
    {
        "name": "GRP Barrackpore",
        "location": "Barrackpore Railway Station, North Kolkata",
        "phone": "033-25592847",
        "coordinates": "22.7596° N, 88.3764° E",
        "distance_from_platform": "Main Station Complex",
        "is_24x7": True,
        "services": ["FIR filing", "Complaint registration"],
    },
    {
        "name": "Howrah Town Police Station",
        "location": "Howrah, West Bengal",
        "phone": "033-22660451",
        "coordinates": "22.5930° N, 88.2650° E",
        "is_24x7": True,
        "jurisdiction": "Non-railway crimes in Howrah area",
        "services": ["General complaints", "FIR filing"],
    },
]

WOMEN_SAFETY_KOLKATA_TRAINS = {
    "safe_coaches": {
        "description": "Women-only reserved coaches",
        "coaches": [
            {
                "position": "B1, B2, B3",
                "designation": "Yellow marked coaches",
                "availability": "All local trains 7 AM - 11 PM",
                "rules": "Only women and children ≤12 can board",
            }
        ],
    },
    "peak_hours": {
        "morning_rush": "7:00 AM - 10:00 AM",
        "evening_rush": "5:00 PM - 9:00 PM",
        "crowding_level": "EXTREME (avoid if possible)",
        "safety_tips": "Stick with fellow passengers, alert TC if harassed",
    },
    "emergency_procedures": {
        "panic_button": {
            "description": "Emergency alarm on train corridor",
            "location": "Near coach junctions and ends",
            "action": "Train stops at next station, crew responds",
            "usage": "Only for immediate danger",
        },
        "emergency_communication": {
            "method": "Call/SMS emergency number",
            "number": "1091 or 100",
            "gps_auto": "Location auto-shared if phone has GPS enabled",
        },
        "deboard_safely": {
            "protocol": "Get down with crowd or ask TC for escort",
            "at_night": "Exit at well-lit platforms, not between coaches",
        },
    },
    "at_station": {
        "safe_areas": [
            "Women Helpdesk (if available)",
            "Ticket office area (well-lit, personnel present)",
            "GRP office (24/7 at major stations)",
        ],
        "avoid": [
            "Deserted platforms at night",
            "Toilet areas during off-peak hours",
            "Stairways with few people",
        ],
    },
    "routes_high_risk": [
        {
            "route": "Naihati - Sealdah (evening hours)",
            "risk_level": "MEDIUM",
            "recommendation": "Use women-only coaches",
        },
        {
            "route": "Barasat - Sealdah (late evening)",
            "risk_level": "MEDIUM",
            "recommendation": "Travel in groups when possible",
        },
        {
            "route": "Barrackpore - Howrah (isolated areas)",
            "risk_level": "MEDIUM",
            "recommendation": "Alert TC of your destination",
        },
    ],
    "if_harassed": {
        "immediate": [
            "1️⃣ Move to more crowded coach if possible",
            "2️⃣ Alert TC/TTE on train immediately",
            "3️⃣ Call 1091 (women helpline) or 100 (police)",
            "4️⃣ Document harasser's features, coach number, time",
        ],
        "after_incident": [
            "File complaint at nearest GRP office",
            "Ask for FIR number and tracking reference",
            "Preserve evidence (torn clothes, photos if safe)",
            "Get witness contact details if available",
        ],
        "compensation_eligible": [
            "Compensation under Railways Act, 2016",
            "Amount: ₹50,000 - ₹5,00,000 (depending on severity)",
            "Apply via CPGRAMS or GRP directly",
        ],
    },
}

GRIEVANCE_FILING_PROCESS = {
    "immediate_steps": [
        "Report to Ticket Inspector/TTE on train if possible",
        "Get down at next major station (Howrah/Sealdah)",
        "Go to GRP office at that station",
        "Speak to duty officer and request FIR",
    ],
    "documentation_needed": [
        "Your ID proof (Aadhaar, Voter ID, DL, Passport)",
        "Contact number and address",
        "Description of incident (time, location, train number)",
        "Suspect description if possible",
        "Witness names/contacts if any",
    ],
    "fir_process": {
        "step_1": "Submit complaint to GRP",
        "step_2": "Officer drafts FIR (usually 30-60 minutes)",
        "step_3": "FIR number auto-generated",
        "step_4": "Copy provided to you",
        "step_5": "Investigation begins",
        "step_6": "Status tracked via CPGRAMS portal",
    },
    "tracking": {
        "reference_format": "RM-YYYYMMDD-XXXXXX (e.g., RM-20260301-B6F6BC)",
        "track_online": "pgportal.gov.in → Enter FIR number",
        "follow_up": "Status usually updated within 5-7 days",
        "complaint_reopenable": "Can reopen if not acted within 30 days",
    },
    "compensation_claims": {
        "eligible_offences": [
            "Sexual harassment, molestation, rape",
            "Serious verbal/physical assault",
            "Chain snatching, theft with violence",
        ],
        "claiming_process": [
            "File FIR first",
            "TTE/GRP provides compensation claim form",
            "Submit with medical/witness reports",
            "Process: 30-90 days",
            "Approval: Ministry of Railways decides",
        ],
        "amount_range": {
            "minor_harassment": "₹10,000-₹50,000",
            "serious_assault": "₹50,000-₹2,00,000",
            "rape_or_critical": "₹2,00,000-₹5,00,000",
        },
        "cpgrams_portal": "pgportal.gov.in - Central Processing for Grievance Redress",
    },
}

LEGAL_RIGHTS_SUMMARY = {
    "your_rights": [
        "Right to safe travel",
        "Right to file FIR without harassment",
        "Right to compensation for violence/harassment",
        "Right to police protection if threatened",
        "Right to witness protection if needed",
    ],
    "police_obligations": [
        "Receive complaint without prejudice",
        "File FIR without delay",
        "Provide FIR copy within 24 hours",
        "Investigate within mandated timeframe",
        "Provide tracking reference",
    ],
    "applicable_laws": {
        "ipc_sections": [
            "IPC 354 - Indecent assault",
            "IPC 354A - Sexual harassment",
            "IPC 354C - Voyeurism",
            "IPC 354D - Stalking",
            "IPC 376 - Rape",
            "IPC 379 - Theft",
            "IPC 350-352 - Assault",
        ],
        "railways_act": [
            "Railways Act 2016 - Section 145 (Railway servant misconduct)",
            "Section 141 - Passenger compensation",
        ],
    },
}

def get_nearest_police_station(user_location: str = None) -> dict:
    """Return nearest GRP station (default: Howrah Junction)."""
    if not user_location:
        return KOLKATA_RAILWAY_POLICE_STATIONS[0]
    
    # Simple fuzzy match
    location_lower = user_location.lower()
    for station in KOLKATA_RAILWAY_POLICE_STATIONS:
        if location_lower in station["name"].lower() or location_lower in station["location"].lower():
            return station
    
    return KOLKATA_RAILWAY_POLICE_STATIONS[0]  # Default to Howrah

def get_resources_for_complaint_type(crime_type: str) -> dict:
    """Get relevant resources based on crime type."""
    resources = {
        "crime_type": crime_type,
        "primary_authority": KOLKATA_RAIL_CONTACTS["primary_authority"],
        "police_stations": KOLKATA_RAILWAY_POLICE_STATIONS,
    }
    
    # Add women-specific resources if applicable
    if crime_type in ["sexual_harassment", "molestation", "eve_teasing", "stalking", "voyeurism"]:
        resources["is_womens_issue"] = True
        resources["womens_helpline"] = KOLKATA_RAIL_CONTACTS["women_specific"]
        resources["safety_info"] = WOMEN_SAFETY_KOLKATA_TRAINS
    
    resources["legal_info"] = LEGAL_RIGHTS_SUMMARY
    resources["grievance_process"] = GRIEVANCE_FILING_PROCESS
    
    return resources
