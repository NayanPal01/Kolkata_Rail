"""
Nirbhaya Sathi — fir_endpoint.py
Session-based conversational FIR endpoints with enhanced suggestion/detection features.
"""

import uuid
import hashlib
from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional, Any
import os

try:
    from .complaint_processor import FIRSession, process_complaint, normalize_crime_type, get_legal_sections, translate_to_english, _call_groq
    from .generate_fir import build_fir_pdf as generate_fir_pdf
    from .train_matcher import detect_train_from_message, find_trains_by_route_and_time
    from .complaint_suggester import suggest_complaint_categories, get_suggestion_options, generate_guided_response
    from .kolkata_rail_resources import get_nearest_police_station, get_resources_for_complaint_type
    from .rag_setup import search_legal_rag
except ImportError:
    from complaint_processor import FIRSession, process_complaint, normalize_crime_type, get_legal_sections, translate_to_english, _call_groq
    from generate_fir import build_fir_pdf as generate_fir_pdf
    from train_matcher import detect_train_from_message, find_trains_by_route_and_time
    from complaint_suggester import suggest_complaint_categories, get_suggestion_options, generate_guided_response
    from kolkata_rail_resources import get_nearest_police_station, get_resources_for_complaint_type
    from rag_setup import search_legal_rag

router = APIRouter()

SUPPORTED_LANGUAGES = [
    {"code": "en", "label": "English", "native": "English"},
    {"code": "bn", "label": "Bengali", "native": "বাংলা"},
    {"code": "hi", "label": "Hindi", "native": "हिंदी"},
]
SUPPORTED_LANGUAGE_CODES = {item["code"] for item in SUPPORTED_LANGUAGES}

# In-memory session store  {session_id: FIRSession}
SESSIONS: dict[str, FIRSession] = {}

# ── Rate Limiting & Duplicate Filtering ───────────────────────────
# Per-IP tracker: { ip: [datetime, ...] }
IP_TRACKER: dict[str, list] = {}
# Recent complaints for duplicate detection: [{ip, text_hash, timestamp}, ...]
RECENT_COMPLAINTS: list[dict] = []

# Severity → priority mapping
SEVERITY_PRIORITY = {
    "CRITICAL": "high",
    "HIGH": "high",
    "MEDIUM": "medium",
    "LOW": "low",
}

# Crime types considered crimes against women (for credibility boost)
CRIMES_AGAINST_WOMEN = {
    "sexual_harassment", "molestation", "stalking", "eve_teasing",
    "voyeurism", "sexual_assault", "rape", "domestic_violence",
}

# Reliable PDF output directory — same folder as this file
PDF_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "generated_firs")
os.makedirs(PDF_DIR, exist_ok=True)


def _compute_credibility(fir_data: dict) -> int:
    """Compute a credibility score (0-100) for the FIR."""
    score = 0
    scoreable_fields = [
        "complainant_name", "complainant_age", "complainant_gender",
        "complainant_phone", "complainant_address", "incident_date",
        "incident_time", "incident_location", "train_number", "description",
    ]
    for field in scoreable_fields:
        val = str(fir_data.get(field, "")).strip()
        if val and val.upper() not in ("", "SKIPPED", "UNKNOWN", "NOT PROVIDED", "NOT SPECIFIED", "NOT APPLICABLE"):
            score += 10  # +10 per filled field (max 100 from 10 fields)

    # +20 for crimes against women
    crime = (fir_data.get("crime_type") or fir_data.get("ml_crime_type") or "").lower().replace(" ", "_")
    if crime in CRIMES_AGAINST_WOMEN:
        score += 20

    # +10 for detailed description (>100 chars)
    desc = str(fir_data.get("description", ""))
    if len(desc) > 100:
        score += 10

    return min(score, 100)


# ── Request / Response models ─────────────────────────────────────
class StartRequest(BaseModel):
    message: Optional[str] = None    # User's first complaint message
    complainant: Optional[Any] = None
    language: Optional[str] = None

class ReplyRequest(BaseModel):
    session_id: str
    message: str                     # User's reply to bot question


class LegacyRequest(BaseModel):
    """Kept for backward compat with old frontend."""
    complaint_text: str
    complainant: Optional[dict] = None
    fir_number: Optional[str] = None


class GeneralChatRequest(BaseModel):
    message: str
    language: str = "en"
    topic: str = "general"

# ── NEW: Suggestion-based request/response ────────────────────────
class SuggestionRequest(BaseModel):
    complaint_text: str
    language: Optional[str] = "en"  # en, hi, bn

class SuggestionResponse(BaseModel):
    complaint_text: str
    primary_category: str
    confidence: float
    reasoning: str
    severity: str
    options: list[dict]  # UI-friendly options
    guided_prompt: str  # Multi-option formatted prompt for user

class TrainDetectionRequest(BaseModel):
    message: str

class TrainDetectionResponse(BaseModel):
    detected: bool
    train_number: Optional[str] = None
    train_name: Optional[str] = None
    detected_by: Optional[str] = None  # explicit_number, route_time_match
    from_station: Optional[str] = None
    to_station: Optional[str] = None
    confidence: Optional[float] = None
    alternatives: Optional[list[dict]] = None

class ResourceRequest(BaseModel):
    crime_type: str  # e.g., sexual_harassment
    complaint_text: Optional[str] = None
    include_police_stations: bool = True
    include_helplines: bool = True
    include_legal_info: bool = True

class ResourceResponse(BaseModel):
    crime_type: str
    primary_authority: Optional[dict] = None
    police_stations: Optional[list[dict]] = None
    helplines: Optional[dict] = None
    legal_info: Optional[dict] = None
    safety_tips: Optional[dict] = None
    compensation_info: Optional[dict] = None


@router.get("/languages")
async def get_languages():
    """UI bootstrap metadata: language picker should be shown first."""
    return {
        "require_language_selection": True,
        "ui_hint": "fullscreen_language_selector",
        "supported_languages": SUPPORTED_LANGUAGES,
        "default": "en",
    }


# ── NEW: Start a conversation ─────────────────────────────────────
@router.post("/fir/start", response_model=ChatResponse)
async def start_fir(req: StartRequest, request: Request):
    """
    User sends their first complaint message.
    Bot extracts all possible fields and asks for the first missing mandatory field.
    """
    # ── Per-IP Rate Limiting (2 FIRs per day) ─────────────────────
    client_ip = request.client.host if request.client else "unknown"
    today = datetime.now().date()

    # Clean old entries
    if client_ip in IP_TRACKER:
        IP_TRACKER[client_ip] = [ts for ts in IP_TRACKER[client_ip] if ts.date() == today]
    else:
        IP_TRACKER[client_ip] = []

    if len(IP_TRACKER[client_ip]) >= 2:
        raise HTTPException(
            status_code=429,
            detail="You have reached your daily limit of 2 complaints. Please try again tomorrow."
        )

    # ── Duplicate Complaint Filtering ─────────────────────────────
    message_text = (req.message or "").strip().lower()
    if message_text:
        text_hash = hashlib.md5(message_text.encode()).hexdigest()
        cutoff = datetime.now() - timedelta(minutes=30)

        # Purge expired entries
        RECENT_COMPLAINTS[:] = [c for c in RECENT_COMPLAINTS if c["timestamp"] > cutoff]

        for rc in RECENT_COMPLAINTS:
            if rc["ip"] == client_ip and rc["text_hash"] == text_hash:
                raise HTTPException(
                    status_code=409,
                    detail="Duplicate complaint detected. You already filed a similar complaint within the last 30 minutes."
                )

        RECENT_COMPLAINTS.append({"ip": client_ip, "text_hash": text_hash, "timestamp": datetime.now()})

    # Track this IP's FIR start
    IP_TRACKER[client_ip].append(datetime.now())

    session_id = str(uuid.uuid4())

    selected_language = (req.language or "").strip().lower()
    if not selected_language:
        return ChatResponse(
            session_id=session_id,
            status="needs_language",
            message="Please choose your language to begin.",
            field="language",
            options=SUPPORTED_LANGUAGES,
            ui_hint="fullscreen_language_selector",
        )

    if selected_language not in SUPPORTED_LANGUAGE_CODES:
        return ChatResponse(
            session_id=session_id,
            status="needs_language",
            message="Unsupported language selected. Please choose a language from the options.",
            field="language",
            options=SUPPORTED_LANGUAGES,
            ui_hint="fullscreen_language_selector",
        )

    session = FIRSession()
    session.language = selected_language

    complainant = req.complainant
    if isinstance(complainant, str) and complainant.strip():
        session.collected["complainant_name"] = complainant.strip()
    elif isinstance(complainant, dict):
        mapping = {
            "name": "complainant_name",
            "full_name": "complainant_name",
            "complainant_name": "complainant_name",
            "age": "complainant_age",
            "complainant_age": "complainant_age",
            "gender": "complainant_gender",
            "complainant_gender": "complainant_gender",
            "phone": "complainant_phone",
            "mobile": "complainant_phone",
            "complainant_phone": "complainant_phone",
            "address": "complainant_address",
            "complainant_address": "complainant_address",
            "id": "complainant_id",
            "id_proof": "complainant_id",
            "complainant_id": "complainant_id",
        }
        for key, target in mapping.items():
            value = complainant.get(key)
            if value is not None and str(value).strip():
                session.collected[target] = str(value).strip()
    SESSIONS[session_id] = session

    message = (req.message or "").strip()
    if not message:
        return ChatResponse(
            session_id=session_id,
            status="awaiting_message",
            message="Language selected. Please describe what happened to start your complaint.",
            field="message",
            ui_hint="chat_input_focus",
        )

    result = session.handle_message(message)

    return ChatResponse(
        session_id=session_id,
        status=result["status"],
        message=result["message"],
        field=result.get("field"),
        options=result.get("options"),
        ui_hint=result.get("ui_hint"),
        allow_custom_input=result.get("allow_custom_input"),
        allow_skip=result.get("allow_skip"),
        extracted_summary=result.get("extracted_summary"),
        fir_number=result.get("fir_data", {}).get("fir_number") if result["status"] == "complete" else None,
        download_url=f"/fir/download/{session_id}" if result["status"] == "complete" else None,
    )


# ── NEW: Continue the conversation ───────────────────────────────
@router.post("/fir/reply", response_model=ChatResponse)
async def reply_fir(req: ReplyRequest):
    """
    User answers the bot's question.
    Bot stores the answer and asks the next missing field (or finalizes).
    """
    session = SESSIONS.get(req.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found or expired.")

    if session.is_complete():
        raise HTTPException(status_code=400, detail="FIR already completed for this session.")

    result = session.handle_message(req.message)

    # If complete — generate PDF immediately and store fir_data on session
    if result["status"] == "complete":
        fir_data = result["fir_data"]
        session.fir_data = fir_data  # persist on session for download fallback

        pdf_path = os.path.join(PDF_DIR, f"fir_{req.session_id}.pdf")
        session.pdf_path = pdf_path  # persist path too

        try:
            generate_fir_pdf(fir_data, pdf_path)
            print(f"✅ PDF saved: {pdf_path}")
            
            # Enrich fir_data with status, priority, credibility
            fir_data["status"] = "pending"
            severity = fir_data.get("severity", "MEDIUM").upper()
            fir_data["priority"] = SEVERITY_PRIORITY.get(severity, "medium")
            fir_data["credibility_score"] = _compute_credibility(fir_data)
            fir_data["filed_timestamp"] = datetime.now().isoformat()

            # Save fir_data to JSON for the Police Dashboard
            json_path = os.path.join(PDF_DIR, f"fir_{req.session_id}.json")
            import json
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(fir_data, f, indent=2, ensure_ascii=False)
            print(f"✅ JSON saved: {json_path}")
                
        except Exception as e:
            print(f"❌ PDF/JSON generation error: {e}")
            raise HTTPException(status_code=500, detail=f"PDF/JSON generation failed: {e}")

        return ChatResponse(
            session_id=req.session_id,
            status="complete",
            message=(
                f"✅ Your FIR has been generated!\n\n"
                f"FIR Number: {fir_data['fir_number']}\n"
                f"Crime: {fir_data['crime_type']}\n"
                f"Authority: {fir_data['routing']['authority']}\n"
                f"Contact: {fir_data['routing']['contact']}\n\n"
                f"Download your FIR using the link below."
            ),
            fir_number=fir_data["fir_number"],
            download_url=f"/fir/download/{req.session_id}",
        )

    return ChatResponse(
        session_id=req.session_id,
        status=result["status"],
        message=result["message"],
        field=result.get("field"),
        options=result.get("options"),
        ui_hint=result.get("ui_hint"),
        allow_custom_input=result.get("allow_custom_input"),
        allow_skip=result.get("allow_skip"),
        extracted_summary=result.get("extracted_summary"),
    )


# ── Police Dashboard: List all FIRs ───────────────────────────────
@router.get("/fir/all")
async def get_all_firs():
    """
    Returns a list of all FIRs generated and stored locally for the dashboard.
    Reads from the JSON files saved alongside the PDFs.
    """
    firs = []
    
    if not os.path.exists(PDF_DIR):
        return []
        
    for filename in os.listdir(PDF_DIR):
        if filename.startswith("fir_") and filename.endswith(".json"):
            session_id = filename[4:-5]  # remove 'fir_' and '.json'
            filepath = os.path.join(PDF_DIR, filename)
            
            try:
                import json
                with open(filepath, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    
                firs.append({
                    "id": session_id,
                    "fir_number": data.get("fir_number", "PENDING"),
                    "date": data.get("incident_date", "Unknown"),
                    "time": data.get("incident_time", "Unknown"),
                    "category": str(data.get("crime_type", "General")).replace("_", " ").title(),
                    "victim": data.get("complainant_name", "Anonymous"),
                    "location": data.get("incident_location", "Unknown"),
                    "severity": data.get("severity", "MEDIUM"),
                    "status": data.get("status", "pending"),
                    "priority": data.get("priority", "medium"),
                    "credibility_score": data.get("credibility_score", 50),
                    "description": data.get("description", ""),
                    "filed_timestamp": data.get("filed_timestamp", ""),
                    "timestamp": os.path.getctime(filepath)
                })
            except Exception as e:
                print(f"Error reading FIR json {filename}: {e}")
                
    # Sort newest first based on file creation timestamp
    firs.sort(key=lambda x: x.get("timestamp", 0), reverse=True)
    return firs


# ── Update FIR status ─────────────────────────────────────────────
class StatusUpdateRequest(BaseModel):
    status: str  # "active" | "pending" | "resolved"

@router.patch("/fir/update-status/{session_id}")
async def update_fir_status(session_id: str, req: StatusUpdateRequest):
    """
    Update the status of a FIR (active / pending / resolved).
    """
    allowed = {"active", "pending", "resolved"}
    if req.status not in allowed:
        raise HTTPException(status_code=400, detail=f"Status must be one of: {', '.join(allowed)}")

    json_path = os.path.join(PDF_DIR, f"fir_{session_id}.json")
    if not os.path.exists(json_path):
        raise HTTPException(status_code=404, detail="FIR not found.")

    import json
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    data["status"] = req.status
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    return {"message": f"Status updated to '{req.status}'", "session_id": session_id, "status": req.status}


# ── Analytics endpoint ────────────────────────────────────────────
@router.get("/fir/analytics")
async def get_fir_analytics():
    """
    Returns analytics data:
    - complaints_per_hour (24-element array)
    - crime_type_distribution
    - status_counts
    - daily_trend (last 7 days)
    """
    import json
    now = datetime.now()

    complaints_per_hour = [0] * 24
    crime_dist: dict[str, int] = {}
    status_counts = {"pending": 0, "active": 0, "resolved": 0}
    daily_buckets: dict[str, int] = {}

    # Prepare last 7 day keys
    for i in range(7):
        d = (now - timedelta(days=i)).strftime("%Y-%m-%d")
        daily_buckets[d] = 0

    if not os.path.exists(PDF_DIR):
        return {
            "complaints_per_hour": complaints_per_hour,
            "crime_type_distribution": crime_dist,
            "status_counts": status_counts,
            "daily_trend": [{"date": k, "count": 0} for k in sorted(daily_buckets.keys())],
        }

    for filename in os.listdir(PDF_DIR):
        if not (filename.startswith("fir_") and filename.endswith(".json")):
            continue
        filepath = os.path.join(PDF_DIR, filename)
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)

            # Status counts
            st = data.get("status", "pending")
            if st in status_counts:
                status_counts[st] += 1
            else:
                status_counts["pending"] += 1

            # Crime distribution
            crime = str(data.get("crime_type", "Other")).replace("_", " ").title()
            crime_dist[crime] = crime_dist.get(crime, 0) + 1

            # Determine filing time
            filed_ts = data.get("filed_timestamp", "")
            if filed_ts:
                try:
                    ft = datetime.fromisoformat(filed_ts)
                except Exception:
                    ft = datetime.fromtimestamp(os.path.getctime(filepath))
            else:
                ft = datetime.fromtimestamp(os.path.getctime(filepath))

            # Complaints per hour (last 24h)
            if (now - ft).total_seconds() < 86400:
                complaints_per_hour[ft.hour] += 1

            # Daily trend
            day_key = ft.strftime("%Y-%m-%d")
            if day_key in daily_buckets:
                daily_buckets[day_key] += 1

        except Exception as e:
            print(f"Analytics read error {filename}: {e}")

    daily_trend = [{"date": k, "count": daily_buckets[k]} for k in sorted(daily_buckets.keys())]

    return {
        "complaints_per_hour": complaints_per_hour,
        "crime_type_distribution": crime_dist,
        "status_counts": status_counts,
        "daily_trend": daily_trend,
    }


# ── Download generated FIR PDF ────────────────────────────────────
@router.get("/fir/download/{session_id}")
async def download_fir(session_id: str, view: bool = False):
    session  = SESSIONS.get(session_id)
    pdf_path = os.path.join(PDF_DIR, f"fir_{session_id}.pdf")
    
    disp_type = "inline" if view else "attachment"

    # If file already exists — serve it directly
    if os.path.exists(pdf_path):
        fir_number = getattr(session, "fir_data", {}).get("fir_number", session_id[:8])
        return FileResponse(
            path=pdf_path,
            media_type="application/pdf",
            filename=f"FIR_{fir_number.replace('/', '_')}.pdf",
            content_disposition_type=disp_type
        )

    # File missing — try to regenerate from stored fir_data
    if session and hasattr(session, "fir_data") and session.fir_data:
        try:
            generate_fir_pdf(session.fir_data, pdf_path)
            print(f"✅ PDF regenerated: {pdf_path}")
            fir_number = session.fir_data.get("fir_number", session_id[:8])
            return FileResponse(
                path=pdf_path,
                media_type="application/pdf",
                filename=f"FIR_{fir_number.replace('/', '_')}.pdf",
                content_disposition_type=disp_type
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"PDF generation failed: {e}")

    raise HTTPException(status_code=404, detail="FIR PDF not found. Session may have expired.")


# ── Session status (for debugging / polling) ──────────────────────
@router.get("/fir/status/{session_id}")
async def fir_status(session_id: str):
    session = SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {
        "session_id": session_id,
        "phase": session.phase,
        "is_complete": session.is_complete(),
        "collected_fields": list(session.collected.keys()),
        "current_field": session.current_field["key"] if session.current_field else None,
    }


# ── LEGACY endpoint (backward compat) ────────────────────────────
@router.post("/process-complaint")
@router.post("/api/complaint/process")
async def process_complaint_legacy(req: LegacyRequest):
    """Old single-shot endpoint — still works."""
    result = process_complaint(
        req.complaint_text,
        req.complainant or {},
        req.fir_number,
    )
    return result


# ═══════════════════════════════════════════════════════════════════
# ─── NEW: ENHANCED ENDPOINTS (NirbhayaSathi 2.0) ────────────────────
# ═══════════════════════════════════════════════════════════════════

# ── NEW: Get complaint suggestions ────────────────────────────────
@router.post("/ai/suggest-categories", response_model=SuggestionResponse)
async def suggest_categories(req: SuggestionRequest):
    """
    Analyze user complaint and suggest categorization options.
    Returns primary suggestion + alternatives for user to choose from.
    """
    try:
        # Get AI suggestion
        suggestion_data = suggest_complaint_categories(req.complaint_text)
        
        # Format into UI options
        options = get_suggestion_options(
            suggestion_data.get("primary_category", "other"),
            suggestion_data.get("alternatives", [])
        )
        
        # Generate guided prompt
        guided_prompt = generate_guided_response(suggestion_data)
        
        return SuggestionResponse(
            complaint_text=req.complaint_text,
            primary_category=suggestion_data.get("primary_category", "other"),
            confidence=suggestion_data.get("confidence", 0.5),
            reasoning=suggestion_data.get("reasoning", ""),
            severity=suggestion_data.get("severity", "MEDIUM"),
            options=options,
            guided_prompt=guided_prompt,
        )
    except Exception as e:
        print(f"Suggestion error: {e}")
        raise HTTPException(status_code=500, detail=f"Suggestion failed: {str(e)}")


# ── NEW: Detect train from message ───────────────────────────────
@router.post("/ai/detect-train", response_model=TrainDetectionResponse)
async def detect_train(req: TrainDetectionRequest):
    """
    Smart train detection from user message.
    Handles explicit numbers, routes, and times.
    """
    try:
        result = detect_train_from_message(req.message)
        
        if result:
            return TrainDetectionResponse(
                detected=True,
                train_number=result.get("train_number"),
                train_name=result.get("train_name"),
                detected_by=result.get("detected_by"),
                from_station=result.get("from_station"),
                to_station=result.get("to_station"),
                confidence=result.get("confidence_score"),
                alternatives=result.get("alternative_matches"),
            )
        else:
            return TrainDetectionResponse(detected=False)
    except Exception as e:
        print(f"Train detection error: {e}")
        raise HTTPException(status_code=500, detail=f"Train detection failed: {str(e)}")


# ── NEW: Get relevant resources ──────────────────────────────────
@router.post("/resources", response_model=ResourceResponse)
async def get_resources(req: ResourceRequest):
    """
    Get relevant resources (police contacts, helplines, legal info)
    based on complaint type.
    """
    try:
        normalized_crime = normalize_crime_type(req.crime_type)
        resources = get_resources_for_complaint_type(normalized_crime)
        
        response = ResourceResponse(
            crime_type=normalized_crime,
        )
        
        if req.include_police_stations:
            response.police_stations = resources.get("police_stations", [])
            response.primary_authority = resources.get("primary_authority")
        
        if req.include_helplines:
            response.helplines = {
                "primary_authority": resources.get("primary_authority"),
                "women_specific": resources.get("womens_helpline"),
            }
        
        if req.include_legal_info:
            complaint_text = (req.complaint_text or "").strip()
            legal_sections = get_legal_sections(normalized_crime, complaint_text)
            response.legal_info = {
                "rights": resources.get("legal_info"),
                "recommended_sections": legal_sections,
            }
            response.compensation_info = resources.get("grievance_process", {}).get("compensation_claims")
        
        response.safety_tips = resources.get("womens_safety") or resources.get("safety_info")
        
        return response
    except Exception as e:
        print(f"Resources error: {e}")
        raise HTTPException(status_code=500, detail=f"Resource fetch failed: {str(e)}")


# ── NEW: Get nearest police station ──────────────────────────────
@router.get("/police-station")
async def get_police_station(location: Optional[str] = None):
    """Get nearest railway police station."""
    try:
        station = get_nearest_police_station(location)
        return {
            "station_name": station["name"],
            "address": station["location"],
            "phone": station["phone"],
            "coordinates": station.get("coordinates"),
            "is_24x7": station.get("is_24x7", True),
            "services": station.get("services", []),
            "distance_from_platform": station.get("distance_from_platform"),
        }
    except Exception as e:
        print(f"Police station error: {e}")
        raise HTTPException(status_code=500, detail=f"Police station lookup failed: {str(e)}")


# ── NEW: Generate checkout summary ───────────────────────────────
@router.post("/fir/summary")
async def generate_fir_summary(session_id: str, locale: str = "en"):
    """
    Generate final summary before FIR finalization.
    Includes tracking reference, authority info, etc.
    """
    session = SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")
    
    if not session.is_complete():
        raise HTTPException(status_code=400, detail="FIR not yet complete.")
    
    try:
        fir_data = getattr(session, "fir_data", {})
        if not fir_data:
            raise HTTPException(status_code=400, detail="FIR data not available.")
        
        # Generate tracking reference
        import re
        fir_num = fir_data.get("fir_number", "")
        tracking_ref = f"RM-{fir_data.get('date', '').replace('/', '')}-{session_id[:6].upper()}"
        
        # Calculate follow-up date (7 days from now)
        from datetime import datetime, timedelta
        follow_up_date = (datetime.now() + timedelta(days=7)).strftime("%d/%m/%Y")
        
        summary = {
            "status": "ready_for_download",
            "fir_number": fir_num,
            "tracking_reference": tracking_ref,
            "filed_date": fir_data.get("date"),
            "follow_up_date": follow_up_date,
            "authority_pill": {
                "name": fir_data.get("routing", {}).get("authority", "GRP"),
                "contact": fir_data.get("routing", {}).get("contact", "9836100333"),
                "status": fir_data.get("routing", {}).get("status", "Registered"),
            },
            "compensation_eligible": fir_data.get("severity") in ["HIGH", "CRITICAL"],
            "compensation_info": "Eligible for compensation under Railways Act, 2016",
            "cpgrams_reference": f"Track online at: pgportal.gov.in with FIR number {fir_num}",
            "complaint_draft_available": True,
            "multilingual_available": ["en", "hi", "bn"],
        }
        
        return summary
    except Exception as e:
        print(f"Summary generation error: {e}")
        raise HTTPException(status_code=500, detail=f"Summary generation failed: {str(e)}")


# ── NEW: Action options after incident detection ─────────────────
@router.post("/fir/actions")
async def get_action_options(req: SuggestionRequest):
    """
    After user describes incident, return 3 action options:
    1. Get complaint letter ready
    2. Who to contact
    3. Know your rights
    Also returns detected entities and authority info.
    """
    try:
        # First check if this is a railway complaint
        session = FIRSession()
        session.language = req.language or "en"
        if not session._is_railway_complaint(req.complaint_text, req.complaint_text):
            return {
                "status": "rejected",
                "message": (
                    "🚫 I'm NischaySathi — I can only help with **railway crime complaints** "
                    "(theft, harassment, assault, robbery, etc. on Indian trains/stations).\n\n"
                    "Please describe a railway incident and I'll help you file an FIR."
                ),
                "detected_entities": None,
                "authority_pill": None,
                "actions": [],
            }
        
        # Detect entities from the complaint
        suggestion_data = suggest_complaint_categories(req.complaint_text)
        
        # If the LLM classified this as a general inquiry (not a crime)
        if suggestion_data.get("primary_category") in ["general_inquiry", "other", None]:
            return {
                "status": "rejected",
                "message": "",
            }

        # Get resources
        crime_type = suggestion_data.get("primary_category", "other")
        resources = get_resources_for_complaint_type(crime_type)
        
        # Try to detect train
        train_info = None
        try:
            train_result = detect_train_from_message(req.complaint_text)
            if train_result:
                train_info = {
                    "train_number": train_result.get("train_number"),
                    "train_name": train_result.get("train_name"),
                    "from_station": train_result.get("from_station"),
                    "to_station": train_result.get("to_station"),
                }
        except Exception:
            pass
        
        # Build detected entities
        detected_entities = {
            "crime_type": suggestion_data.get("primary_category", "other").replace("_", " ").title(),
            "severity": suggestion_data.get("severity", "MEDIUM"),
            "confidence": suggestion_data.get("confidence", 0.5),
            "train": train_info,
        }
        
# RAG and LLM for dynamic rights and roadmap

        import json
        
        dynamic_rights = resources.get("legal_info", {}).get("your_rights", [])
        dynamic_roadmap = [
            "1. Approach the nearest TTE or Railway Guard.",
            "2. File a Zero FIR at any GRP station.",
            "3. Retain your PNR and ticket details as proof."
        ]
        try:
            rag_docs = search_legal_rag(f"{req.complaint_text} {crime_type}", crime_type, 3)
            rag_context = "\n".join([d.get("text", "") for d in rag_docs])
            
            prompt = f"""You are a legal AI for Indian Railways.
Complaint: {req.complaint_text}
Crime: {crime_type}
Relevant Legal Docs:
{rag_context}

Output a VALID JSON object exactly like this:
{{
  "rights": ["You have the right to...", "Right to..."],
  "roadmap": ["1. File a zero FIR at...", "2. Contact RPF...", "3. Capture evidence..."]
}}
Generate specific legal rights and immediate step-by-step roadmap based ONLY on the context and the complaint. Be brief and highly actionable for Indian Railways."""
            
            resp_str = _call_groq([{"role": "user", "content": prompt}], max_tokens=1024, temperature=0.3)
            import re
            match = re.search(r'\{.*\}', resp_str, re.DOTALL)
            if match:
                parsed = json.loads(match.group(0))
                if parsed.get("rights"):
                    dynamic_rights = parsed["rights"]
                if parsed.get("roadmap"):
                    dynamic_roadmap = parsed["roadmap"]
        except Exception as e:
            print(f"RAG Groq extraction error: {e}")

        # Authority info
        authority = resources.get("primary_authority", {})

        # Action options
        actions = [
            {
                "id": "complaint_letter",
                "icon": "📝",
                "title": "Start First Complaint File",
                "description": "File an official FIR complaint with auto-filled details",
                "action": "start_fir",
            },
            {
                "id": "show_roadmap",
                "icon": "🗺️",
                "title": "Roadmap: What to do",
                "description": "Step-by-step guidance on your immediate next actions",
                "action": "show_roadmap",
                "data": {
                    "steps": dynamic_roadmap
                }
            },
            {
                "id": "know_rights",
                "icon": "⚖️",
                "title": "Know your rights",
                "description": "Legal rights, compensation eligibility & CPGRAMS info",
                "action": "show_rights",
                "data": {
                    "legal_info": {"your_rights": dynamic_rights},
                    "compensation": resources.get("grievance_process", {}).get("compensation_claims", {}),
                    "cpgrams": "pgportal.gov.in",
                },
            },
            {
                "id": "where_to_report",
                "icon": "📍",
                "title": "Where to Report",
                "description": "Find out exactly where to officially report this incident",
                "action": "show_where_to_report",
                "data": {
                    "primary": authority,
                    "online": "https://pgportal.gov.in"
                },
            },
            {
                "id": "nearby_police",
                "icon": "🚓",
                "title": "Contact Nearby Police Station",
                "description": "Find phone numbers for the closest GRP/RPF stations",
                "action": "show_nearby_police",
                "data": {
                    "police_stations": resources.get("police_stations", [])[:3],
                    "helplines": resources.get("womens_helpline") or resources.get("alternative_authorities", [])
                },
            },
        ]
        
        return {
            "detected_entities": detected_entities,
            "authority_pill": {
                "name": authority.get("name", "Government Railway Police (GRP)"),
                "contact": authority.get("main_number", "022-22694727"),
            },
            "actions": actions,
            "suggestion": suggestion_data,
        }
    except Exception as e:
        print(f"Actions error: {e}")
        raise HTTPException(status_code=500, detail=f"Actions generation failed: {str(e)}")


# ── NEW: General Chat (Groq + RAG) ──────────────────────────────
@router.post("/fir/chat")
async def general_chat(req: GeneralChatRequest):
    """
    Groq+RAG powered general chatbot for NischaySathi.
    Handles:
    - Railway safety questions
    - Legal rights queries
    - Complaint guidance
    - General railway info
    Rejects completely unrelated topics.
    """
    try:
        user_msg = req.message.strip()
        lang = req.language or "en"

        # Translate if not English
        english_msg = translate_to_english(user_msg, lang) if lang != "en" else user_msg

        # Try RAG to get relevant legal context
        rag_context = ""
        try:
            rag_docs = search_legal_rag(english_msg, "general", 3)
            if rag_docs:
                rag_context = "\n".join([d.get("text", "") for d in rag_docs[:3]])
        except Exception:
            pass

        # Build Groq prompt
        system_prompt = f"""You are NischaySathi, an AI-powered railway safety assistant for Kolkata suburban trains (Eastern Railway, India).

YOUR CAPABILITIES:
- Answer questions about railway safety, women's safety, legal rights for railway passengers
- Explain Indian laws related to railway crimes (IPC sections, Railways Act, BNSS)
- Guide users on filing FIR, complaint procedures, GRP/RPF processes
- Provide info about Kolkata stations, train safety tips, emergency contacts
- Explain compensation eligibility under Railways Act
- Answer about your own features (NischaySathi bot capabilities)

RULES:
- Be warm, empathetic and helpful — like a knowledgeable friend
- If someone describes a crime/incident, suggest they use the complaint filing feature
- For completely unrelated topics (coding, cooking, movies, etc.), politely redirect: "I'm NischaySathi, focused on railway safety. I can help with train safety, legal rights, or filing complaints."
- Use the legal context below if relevant
- Keep answers concise but informative (3-5 sentences max)
- If user asks in Hindi/Bengali, respond in that language

LEGAL CONTEXT FROM DATABASE:
{rag_context if rag_context else "No specific legal context found for this query."}"""

        response_text = _call_groq(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": english_msg},
            ],
            max_tokens=500,
            temperature=0.5,
        )

        return {
            "status": "ok",
            "message": response_text,
            "source": "groq_rag",
            "language": lang,
        }
    except Exception as e:
        print(f"Chat error: {e}")
        # Fallback response
        return {
            "status": "ok",
            "message": "I'm NischaySathi, your railway safety companion. I can help you file complaints, know your legal rights, or guide you on railway safety. Please describe an incident or ask a question about railway safety.",
            "source": "fallback",
            "language": req.language,
        }


# ── NEW: Send FIR to Police (with double verification) ──────────
@router.post("/fir/send-to-police")
async def send_fir_to_police(session_id: str, confirmed: bool = False):
    """
    Send completed FIR to police.
    Requires double confirmation (confirmed=true on second call).
    """
    session = SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")

    if not session.is_complete():
        raise HTTPException(status_code=400, detail="FIR is not complete yet. Please finish filling all details first.")

    fir_data = getattr(session, "fir_data", None)
    if not fir_data:
        raise HTTPException(status_code=400, detail="No FIR data found. Please complete the complaint first.")

    if not confirmed:
        # First call — show verification summary
        return {
            "status": "pending_confirmation",
            "message": "⚠️ Please verify these details before sending to police:",
            "verification": {
                "fir_number": fir_data.get("fir_number"),
                "complainant_name": fir_data.get("complainant_name"),
                "crime_type": fir_data.get("crime_type"),
                "incident_date": fir_data.get("incident_date"),
                "incident_time": fir_data.get("incident_time"),
                "train_number": fir_data.get("train_number"),
                "station": fir_data.get("incident_station"),
                "authority": fir_data.get("routing", {}).get("authority"),
                "severity": fir_data.get("severity"),
            },
            "confirm_prompt": "Are you sure you want to send this FIR to the police? This action cannot be undone.",
        }

    # Second call (confirmed=true) — "send" the FIR
    from datetime import datetime, timedelta
    import hashlib

    now = datetime.now()
    tracking_hash = hashlib.md5(f"{session_id}{now.isoformat()}".encode()).hexdigest()[:8].upper()
    tracking_ref = f"RM-{now.strftime('%Y%m%d')}-{tracking_hash}"
    follow_up = (now + timedelta(days=7)).strftime("%d/%m/%Y")

    return {
        "status": "sent",
        "message": (
            f"✅ Your FIR has been sent to {fir_data.get('routing', {}).get('authority', 'GRP')}!\n\n"
            f"📋 FIR Number: {fir_data.get('fir_number')}\n"
            f"🔍 Tracking Reference: {tracking_ref}\n"
            f"📅 Follow-up by: {follow_up}\n"
            f"📞 Police Contact: {fir_data.get('routing', {}).get('contact', '9836100333')}\n\n"
            f"Keep your tracking reference safe. You can track online at pgportal.gov.in"
        ),
        "tracking_reference": tracking_ref,
        "follow_up_date": follow_up,
        "authority": fir_data.get("routing", {}).get("authority"),
        "fir_number": fir_data.get("fir_number"),
    }