"""
Nirbhaya Sathi — train_matcher.py
Smart train detection from user messages.
Matches train numbers, routes, and times to identify trains.
"""

import json
import os
import re
from datetime import datetime, timedelta
from difflib import SequenceMatcher

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TRAINS_FILE = os.path.join(BASE_DIR, "..", "crowdIntelligence", "kolkata_trains.json")

# Load trains once on import
_TRAINS_CACHE = None

def _load_trains():
    """Load kolkata_trains.json (cached)."""
    global _TRAINS_CACHE
    if _TRAINS_CACHE is not None:
        return _TRAINS_CACHE
    try:
        with open(TRAINS_FILE, 'r', encoding='utf-8') as f:
            _TRAINS_CACHE = json.load(f)
        return _TRAINS_CACHE
    except Exception as e:
        print(f"Error loading trains: {e}")
        return []

def _station_fuzzy_match(text: str, known_stations: set) -> str | None:
    """Fuzzy match station name from text to known stations."""
    text_lower = text.lower()
    for station in known_stations:
        station_lower = station.lower()
        # Exact substring match
        if station_lower in text_lower or text_lower in station_lower:
            return station
        # Try fuzzy matching
        ratio = SequenceMatcher(None, text_lower, station_lower).ratio()
        if ratio > 0.85:
            return station
    return None

def extract_train_number(text: str) -> str | None:
    """Extract explicit train number from text (e.g., 'train 28362')."""
    # Patterns: "train 28362", "28362", "train no 28362"
    patterns = [
        r'train\s+(?:no\.?|number)?\s*(\d{5})',
        r'(?:train|no\.?)\s+(\d{5})',
        r'\b(\d{5})\b',
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            num = match.group(1)
            if num.startswith(('3', '6', '1')):  # Valid train prefixes
                return num
    return None

def extract_route_and_time(text: str) -> tuple[str | None, str | None]:
    """Extract route (from → to) and time from text."""
    trains = _load_trains()
    if not trains:
        return None, None

    # All known stations
    all_stations = set()
    for train in trains:
        if "stops" in train:
            for stop in train["stops"]:
                if isinstance(stop, dict) and "station" in stop:
                    all_stations.add(stop["station"])
        if "origin" in train:
            all_stations.add(train["origin"])
        if "destination" in train:
            all_stations.add(train["destination"])

    # Find route patterns like "A to B" or "A → B"
    route_patterns = [
        r'(?:from|originating?\s+(?:at|from)?|starting?\s+from)[\s:]*([^→→\-,]+?)\s+(?:to|→|->|heading|till|destination)\s+([^,\.]+?)(?:\s+at|\s+on|\s*$)',
        r'([^→\-,]+?)\s+(?:to|→|->|till)\s+([^,\.]+?)(?:\s+at|\s+on|\s*$)',
    ]
    
    from_station = None
    to_station = None
    
    for pattern in route_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            from_text = match.group(1).strip()
            to_text = match.group(2).strip()
            from_station = _station_fuzzy_match(from_text, all_stations)
            to_station = _station_fuzzy_match(to_text, all_stations)
            if from_station and to_station:
                break

    # Extract time (e.g., "3:45 pm", "15:45", "3 pm")
    time_val = None
    time_patterns = [
        r'(\d{1,2}):?(\d{2})?\s*(?:am|pm|AM|PM|a\.m|p\.m)',
        r'(?:at|around|near)\s+(\d{1,2}):?(\d{2})?\s*(?:am|pm|AM|PM)?',
        r'(\d{1,2})\s*(?:am|pm|AM|PM)',
    ]
    for pattern in time_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            hour = int(match.group(1))
            minute = int(match.group(2)) if match.group(2) else 0
            is_pm = 'pm' in text[match.start():match.end()].lower()
            if is_pm and hour < 12:
                hour += 12
            time_val = f"{hour:02d}:{minute:02d}"
            break

    return (from_station, to_station), time_val

def find_trains_by_route_and_time(from_station: str, to_station: str, time_str: str | None) -> list[dict]:
    """
    Find trains matching the route and optionally time.
    Returns list of matching trains with confidence scores.
    """
    trains = _load_trains()
    if not trains or not from_station or not to_station:
        return []

    matches = []
    query_hour = None
    if time_str:
        parts = time_str.split(':')
        query_hour = int(parts[0])

    for train in trains:
        origin = train.get("origin", "").lower()
        dest = train.get("destination", "").lower()
        stops = train.get("stops", [])

        from_match = from_station.lower() in origin or origin in from_station.lower()
        to_match = to_station.lower() in dest or dest in to_station.lower()

        # Also check if route is in stops
        if not (from_match and to_match):
            stop_stations = [s.get("station", "").lower() if isinstance(s, dict) else s.lower() for s in stops]
            from_in_stops = any(from_station.lower() in station for station in stop_stations)
            to_in_stops = any(to_station.lower() in station for station in stop_stations)
            if from_in_stops and to_in_stops:
                from_match = to_match = True

        if from_match and to_match:
            score = 1.0
            # Bonus for exact match
            if train.get("origin", "").lower() == from_station.lower():
                score += 0.1
            if train.get("destination", "").lower() == to_station.lower():
                score += 0.1

            # Penalty/bonus by time (if mentioned)
            if query_hour is not None and "departure_time" in train:
                try:
                    train_time_str = train["departure_time"]
                    train_hour = int(train_time_str.split(':')[0])
                    hour_diff = abs(train_hour - query_hour)
                    if hour_diff == 0:
                        score += 0.2
                    elif hour_diff <= 2:
                        score += 0.05
                    else:
                        score -= 0.05 * hour_diff
                except:
                    pass

            matches.append({
                "train_number": train.get("number", ""),
                "train_name": train.get("name", ""),
                "origin": train.get("origin", ""),
                "destination": train.get("destination", ""),
                "departure_time": train.get("departure_time", ""),
                "score": max(0, score),
            })

    # Sort by score descending
    matches.sort(key=lambda x: x["score"], reverse=True)
    return matches[:5]  # Return top 5

def detect_train_from_message(message: str) -> dict | None:
    """
    Comprehensive train detection from user message.
    Returns {'train_number', 'train_name', 'detected_by'} or None.
    """
    trains = _load_trains()
    
    # 1. Try explicit train number
    train_num = extract_train_number(message)
    if train_num:
        for train in trains:
            if train.get("number") == train_num:
                return {
                    "train_number": train_num,
                    "train_name": train.get("name", ""),
                    "detected_by": "explicit_number",
                }

    # 2. Try route + time matching
    route, time_val = extract_route_and_time(message)
    if route:
        from_station, to_station = route
        matches = find_trains_by_route_and_time(from_station, to_station, time_val)
        if matches and matches[0]["score"] > 0.5:  # Confidence threshold
            best = matches[0]
            return {
                "train_number": best["train_number"],
                "train_name": best["train_name"],
                "detected_by": "route_time_match",
                "from_station": from_station,
                "to_station": to_station,
                "confidence_score": best["score"],
                "alternative_matches": matches[1:5],
            }

    return None
