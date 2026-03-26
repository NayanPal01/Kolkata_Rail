"""
KolkataRail — main.py  v3.0
Signal fusion:
  • Historical (Neo4j CrowdReports)  — weight 0.50
  • Trend (7-day shift)              — weight 0.30
  • Live user reviews (last 1 hr)    — weight 0.20  (replaces fallback when ≥1 review)
  • Weather (OpenWeatherMap)         — additive bonus on top, NOT a base signal
Intermediate-station (via) search supported via STOPS_AT graph traversal.
"""

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from neo4j import GraphDatabase
from neo4j.exceptions import SessionExpired, ServiceUnavailable
from dotenv import load_dotenv
import pickle, os, time, httpx
from datetime import datetime, timedelta

load_dotenv()
NEO4J_URI      = os.getenv("NEO4J_URI")
NEO4J_USER     = os.getenv("NEO4J_USER")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")
WEATHER_KEY    = os.getenv("OPENWEATHERMAP_KEY", "")

app = FastAPI(title="KolkataRail API", version="3.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Simulation GPS router ──────────────────────────────────────────────────
try:
    from simulation_endpoint import router as sim_router
    app.include_router(sim_router)
    print("✅ Simulation endpoints loaded (/sim/*)")
except ImportError as e:
    print(f"⚠️  Simulation module not loaded: {e}")

# ── Serve simulation.html + nischaysathi.html from project root ────────────
from fastapi.responses import FileResponse
import pathlib
_PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent

@app.get("/simulation")
async def serve_simulation():
    return FileResponse(str(_PROJECT_ROOT / "simulation.html"), media_type="text/html")

@app.get("/nischaysathi")
async def serve_nischaysathi():
    return FileResponse(str(_PROJECT_ROOT / "nischaysathi.html"), media_type="text/html")

driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(BASE_DIR, "crowd_model.pkl"), "rb") as f:
    bundle = pickle.load(f)

rf_model   = bundle["model"]
le_weather = bundle["le_weather"]
le_line    = bundle["le_line"]
le_station = bundle["le_station"]
le_label   = bundle["le_label"]
le_train   = bundle.get("le_train", None)


# ── Neo4j helpers ──────────────────────────────────────────────────────────────
def run_cypher(query, params=None, retries=3):
    global driver
    for attempt in range(retries):
        try:
            with driver.session() as session:
                return list(session.run(query, params or {}))
        except (SessionExpired, ServiceUnavailable):
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
                driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
            else:
                raise
        except Exception:
            raise


@app.on_event("startup")
def ping_neo4j():
    try:
        run_cypher("RETURN 1")
        print("✅ Neo4j connected")
    except Exception as e:
        print(f"⚠️  Neo4j ping failed: {e}")


# ══════════════════════════════════════════════════════════════════════════════
# SIGNAL 1 — Historical crowd score  (base weight 0.50)
# ══════════════════════════════════════════════════════════════════════════════
def get_historical_score(train_number, day_type, hour):
    hour_bucket = f"{hour:02d}:00-{(hour+1)%24:02d}:00"
    try:
        result = run_cypher("""
            MATCH (cr:CrowdReport)
            WHERE cr.train_number = $num
              AND cr.day_type     = $day_type
              AND cr.hour_bucket  = $bucket
            RETURN count(cr) AS total,
                   sum(CASE WHEN cr.crowd_level = 'RED'    THEN 1 ELSE 0 END) AS red,
                   sum(CASE WHEN cr.crowd_level = 'YELLOW' THEN 1 ELSE 0 END) AS yellow,
                   sum(CASE WHEN cr.crowd_level = 'GREEN'  THEN 1 ELSE 0 END) AS green
        """, {"num": train_number, "day_type": day_type, "bucket": hour_bucket})
    except Exception:
        return {"score": 40, "total": 0, "confidence": "low", "badge": None}

    row = result[0] if result else None
    if not row or row["total"] == 0:
        return {"score": 40, "total": 0, "confidence": "low", "badge": None}

    total      = row["total"]
    score      = int(row["red"] / total * 100 + row["yellow"] / total * 50)
    badge      = "RED" if score >= 70 else ("YELLOW" if score >= 40 else "GREEN")
    confidence = "high" if total >= 10 else "medium" if total >= 4 else "low"

    return {"score": score, "total": total, "confidence": confidence, "badge": badge,
            "breakdown": {"red": row["red"], "yellow": row["yellow"], "green": row["green"]}}


# ══════════════════════════════════════════════════════════════════════════════
# SIGNAL 2 — Trend detection  (weight 0.30)
# ══════════════════════════════════════════════════════════════════════════════
def get_trend_score(train_number, day_type, hour):
    hour_bucket = f"{hour:02d}:00-{(hour+1)%24:02d}:00"
    cutoff      = (datetime.now() - timedelta(days=7)).isoformat()
    try:
        baseline = run_cypher("""
            MATCH (cr:CrowdReport)
            WHERE cr.train_number = $num AND cr.day_type = $day_type
              AND cr.hour_bucket  = $bucket
            RETURN count(cr) AS total,
                   sum(CASE WHEN cr.crowd_level = 'RED' THEN 1 ELSE 0 END) AS red
        """, {"num": train_number, "day_type": day_type, "bucket": hour_bucket})

        recent = run_cypher("""
            MATCH (cr:CrowdReport)
            WHERE cr.train_number = $num AND cr.day_type = $day_type
              AND cr.hour_bucket  = $bucket AND cr.timestamp >= $cutoff
            RETURN count(cr) AS total,
                   sum(CASE WHEN cr.crowd_level = 'RED' THEN 1 ELSE 0 END) AS red
        """, {"num": train_number, "day_type": day_type, "bucket": hour_bucket, "cutoff": cutoff})
    except Exception:
        return {"score": 30, "trend": "unknown"}

    b = baseline[0] if baseline else None
    r = recent[0]   if recent   else None

    if not b or b["total"] == 0:
        return {"score": 30, "trend": "unknown"}

    b_pct = b["red"] / b["total"]
    if not r or r["total"] == 0:
        return {"score": 25, "trend": "stable"}

    shift = (r["red"] / r["total"]) - b_pct
    if   shift > 0.20:  return {"score": 85, "trend": "spiking"}
    elif shift > 0.10:  return {"score": 60, "trend": "worsening"}
    elif shift > -0.05: return {"score": 30, "trend": "stable"}
    elif shift > -0.15: return {"score": 10, "trend": "improving"}
    else:               return {"score": 0,  "trend": "clear"}


# ══════════════════════════════════════════════════════════════════════════════
# SIGNAL 3 — Live user reviews  (weight 0.20)
# Queries CrowdReports submitted in the last 60 minutes for this train
# ══════════════════════════════════════════════════════════════════════════════
def get_live_review_score(train_number, hour):
    hour_bucket = f"{hour:02d}:00-{(hour+1)%24:02d}:00"
    cutoff      = (datetime.now() - timedelta(hours=1)).isoformat()
    try:
        result = run_cypher("""
            MATCH (cr:CrowdReport)
            WHERE cr.train_number = $num
              AND cr.hour_bucket  = $bucket
              AND cr.timestamp   >= $cutoff
            RETURN count(cr) AS total,
                   sum(CASE WHEN cr.crowd_level = 'RED'    THEN 1 ELSE 0 END) AS red,
                   sum(CASE WHEN cr.crowd_level = 'YELLOW' THEN 1 ELSE 0 END) AS yellow,
                   sum(CASE WHEN cr.crowd_level = 'GREEN'  THEN 1 ELSE 0 END) AS green
        """, {"num": train_number, "bucket": hour_bucket, "cutoff": cutoff})
    except Exception:
        return {"score": 0, "total": 0, "has_data": False}

    row = result[0] if result else None
    if not row or row["total"] == 0:
        return {"score": 0, "total": 0, "has_data": False}

    total = row["total"]
    score = int(row["red"] / total * 100 + row["yellow"] / total * 50)
    return {
        "score":    score,
        "total":    total,
        "has_data": True,
        "breakdown": {"red": row["red"], "yellow": row["yellow"], "green": row["green"]},
    }


# ══════════════════════════════════════════════════════════════════════════════
# SIGNAL 4 — Weather (OpenWeatherMap, Kolkata)
# NOT a base weight — used as additive bonus so it doesn't override real data
# ══════════════════════════════════════════════════════════════════════════════
_weather_cache = {"data": None, "expires": datetime.min}

async def get_weather_score():
    global _weather_cache
    if _weather_cache["data"] and datetime.now() < _weather_cache["expires"]:
        return _weather_cache["data"]

    if WEATHER_KEY:
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                r    = await client.get(
                    "https://api.openweathermap.org/data/2.5/weather",
                    params={"q": "Kolkata,IN", "appid": WEATHER_KEY, "units": "metric"},
                )
                data = r.json()
                rain = data.get("rain", {}).get("1h", 0)
                wid  = data["weather"][0]["id"]
                temp = data["main"]["temp"]
                main = data["weather"][0]["main"]

                if rain > 10 or wid < 300:
                    result = {"condition": "heavy_rain", "score": 80,
                              "description": f"Heavy rain ({rain:.1f}mm/hr) — expect +30% crowd", "temp": temp}
                elif rain > 2 or 300 <= wid < 600:
                    result = {"condition": "rain", "score": 45,
                              "description": "Rain — moderate crowd increase expected", "temp": temp}
                elif 700 <= wid < 800:
                    result = {"condition": "fog",  "score": 20,
                              "description": "Fog/haze — possible delays", "temp": temp}
                else:
                    result = {"condition": "clear", "score": 0,
                              "description": f"{main}, {temp:.0f}°C — no weather impact", "temp": temp}

                _weather_cache = {"data": result, "expires": datetime.now() + timedelta(minutes=30)}
                return result
        except Exception as e:
            print(f"  Weather API error: {e}")

    month = datetime.now().month
    if month in [6, 7, 8, 9]:
        result = {"condition": "rain",  "score": 45,
                  "description": "Monsoon season — moderate crowd increase expected", "temp": 32}
    elif month in [12, 1, 2]:
        result = {"condition": "fog",   "score": 15,
                  "description": "Winter fog possible — check before travel", "temp": 18}
    else:
        result = {"condition": "clear", "score": 0,
                  "description": "Clear skies — no weather impact", "temp": 28}

    _weather_cache = {"data": result, "expires": datetime.now() + timedelta(minutes=30)}
    return result


# ══════════════════════════════════════════════════════════════════════════════
# SIGNAL FUSION  50 / 30 / 20
#
#   With live reviews:    hist*0.50 + trend*0.30 + live*0.20  + weather_bonus
#   Without live reviews: hist*0.65 + trend*0.35              + weather_bonus
#
# Weather bonus (additive, capped so it can't flip GREEN→RED alone):
#   heavy_rain → +12 pts | rain → +6 pts | fog → +3 pts | clear → 0
# ══════════════════════════════════════════════════════════════════════════════
WEATHER_BONUS = {"heavy_rain": 12, "rain": 6, "fog": 3, "humid": 2, "clear": 0}

def compute_final_badge(hist_score, trend_score, live_score, live_has_data, weather_condition):
    if live_has_data:
        base = hist_score * 0.50 + trend_score * 0.30 + live_score * 0.20
    else:
        base = hist_score * 0.65 + trend_score * 0.35

    bonus = WEATHER_BONUS.get(weather_condition, 0)
    final = round(min(100, base + bonus))

    if final >= 70:   return {"badge": "RED",    "color": "red",    "score": final}
    elif final >= 40: return {"badge": "YELLOW", "color": "yellow", "score": final}
    else:             return {"badge": "GREEN",  "color": "green",  "score": final}


# ══════════════════════════════════════════════════════════════════════════════
# ML PREDICTION — fallback when historical data thin (< 4 reports)
# ══════════════════════════════════════════════════════════════════════════════
ML_TO_NEO   = {"AVOID": "RED", "CAUTION": "YELLOW", "SAFE": "GREEN"}
STATION_MAP = {
    "Howrah Jn": "Howrah", "Howrah Junction": "Howrah",
    "Shalimar": "Shalimar", "Santragachi Jn": "Santragachi",
    "Bandel Jn": "Bandel",  "Burdwan": "Burdwan",
    "Sealdah": "Sealdah",   "Dum Dum Jn": "Dum Dum",
    "Barrackpore": "Barrackpore", "Naihati Jn": "Naihati",
    "Barasat": "Barasat",   "Ranaghat": "Ranaghat",
    "Krishnanagar City Jn": "Krishnanagar",
    "Kharagpur Jn": "Kharagpur",
}
LINE_MAP = {
    "ER_MAIN":    "ER_MAIN",  "ER_CHORD":   "ER_CHORD",
    "ER_SEALDAH": "ER_MAIN",  "SER_MAIN":   "SER_MAIN",
    "CIRCULAR":   "CIRCULAR",
}

def get_ml_prediction(station, line, hour, day_of_week, month, train_number=None):
    import pandas as pd
    norm_s = STATION_MAP.get(station, station.split(" Jn")[0].strip())
    if norm_s not in le_station.classes_: norm_s = "Howrah"
    norm_l = LINE_MAP.get(line, "ER_MAIN")
    try:
        w_enc = le_weather.transform(["clear"])[0]
        l_enc = le_line.transform([norm_l])[0]    if norm_l in le_line.classes_    else 0
        s_enc = le_station.transform([norm_s])[0] if norm_s in le_station.classes_ else 0
        t_enc = 0
        if le_train is not None and train_number:
            tn    = str(train_number)
            t_enc = le_train.transform([tn])[0] if tn in le_train.classes_ else 0
    except Exception:
        w_enc = l_enc = s_enc = t_enc = 0

    is_peak = 1 if (6 <= hour <= 10 or 16 <= hour <= 20) else 0

    X = pd.DataFrame(
        [[hour, day_of_week, t_enc, s_enc, l_enc, month, w_enc, 0, is_peak]],
        columns=["hour_of_day","day_of_week","train_enc","station_enc",
                 "line_enc","month","weather_enc","is_holiday","is_peak"]
    )
    proba   = rf_model.predict_proba(X)[0]
    classes = le_label.classes_  # ['AVOID', 'CAUTION', 'SAFE']

    # Probability map with Neo4j-compatible labels (AVOID→RED, CAUTION→YELLOW, SAFE→GREEN)
    proba_map = {}
    for cls, p in zip(classes, proba):
        proba_map[ML_TO_NEO.get(cls, cls)] = round(float(p), 3)

    # Score compatible with historical formula: (red_frac)*100 + (yellow_frac)*50
    score = int(proba_map.get("RED", 0) * 100 + proba_map.get("YELLOW", 0) * 50)
    badge = "RED" if score >= 70 else ("YELLOW" if score >= 40 else "GREEN")

    return {
        "badge":         badge,
        "score":         score,
        "confidence":    round(float(max(proba)) * 100, 1),
        "probabilities": proba_map,
    }


# ══════════════════════════════════════════════════════════════════════════════
# COMPUTE BADGE — orchestrates all four signals
# ══════════════════════════════════════════════════════════════════════════════
CROWD_LABELS = {"RED": "🔴 Avoid", "YELLOW": "🟡 Caution", "GREEN": "🟢 Safe"}
BADGE_RANK   = {"RED": 2, "YELLOW": 1, "GREEN": 0}

async def compute_crowd_badge(train_number, line, origin, depart_time, weather):
    try:
        hour = int(depart_time.split(":")[0])
    except Exception:
        hour = 8
    now      = datetime.now()
    wd       = now.weekday()
    day_type = "sunday" if wd == 6 else ("saturday" if wd == 5 else "weekday")

    hist  = get_historical_score(train_number, day_type, hour)
    trend = get_trend_score(train_number, day_type, hour)
    live  = get_live_review_score(train_number, hour)
    ml    = get_ml_prediction(origin, line, hour, wd, now.month, train_number)

    if hist["total"] >= 4:
        base_score = hist["score"]
        source     = "fusion"
    else:
        base_score = ml["score"]
        source     = "ml+trend"

    result = compute_final_badge(
        base_score, trend["score"],
        live["score"], live["has_data"],
        weather["condition"]
    )

    reason_map = {
        "RED":    f"Avoid — very crowded at {hour:02d}:00 on {day_type}s",
        "YELLOW": f"Caution — moderate crowd at {hour:02d}:00",
        "GREEN":  f"Safe — comfortable at {hour:02d}:00 on {day_type}s",
    }
    if trend["trend"] == "spiking":
        reason_map["RED"] = f"Crowd surge detected — worse than usual at {hour:02d}:00"
    if live["has_data"]:
        n = live["total"]
        reason_map = {k: v + f" · {n} live report{'s' if n>1 else ''}"
                      for k, v in reason_map.items()}
    if weather["condition"] in ["rain", "heavy_rain"]:
        reason_map = {k: v + f" + {weather['description'].split('—')[0].strip().lower()}"
                      for k, v in reason_map.items()}

    return {
        **result,
        "reason":            reason_map[result["badge"]],
        "source":            source,
        "trend":             trend["trend"],
        "live_reports":      live["total"],
        "live_used":         live["has_data"],
        "weather_condition": weather["condition"],
        "ml_prediction":     ml,
        "historical_total":  hist["total"],
    }


# ── Request models ─────────────────────────────────────────────────────────────
class TrainSearchRequest(BaseModel):
    from_station: str
    to_station:   str = None
    via_station:  str = None   # optional intermediate stop

class CrowdReportRequest(BaseModel):
    train_number: str
    crowd_level:  str          # RED | YELLOW | GREEN
    user_id:      str = "anonymous"

class PredictRequest(BaseModel):
    from_station: str
    to_station:   str
    travel_time:  str
    date:         str = None
    via_station:  str = None


# ── Endpoints ──────────────────────────────────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "ok", "service": "KolkataRail API v3.0"}


@app.get("/api/stations")
def get_stations():
    try:
        result = run_cypher("MATCH (s:Station) RETURN s.name AS station ORDER BY s.name")
        stations = [row["station"] for row in result if row["station"]]
        if stations:
            return {"stations": stations, "source": "neo4j"}
    except Exception as e:
        print(f"  /api/stations error: {e}")
    return {"stations": [], "source": "fallback"}


# ══════════════════════════════════════════════════════════════════════════════
# SEARCH — with optional via_station intermediate stop
# ══════════════════════════════════════════════════════════════════════════════
@app.post("/api/trains/search")
async def search_trains(req: TrainSearchRequest):
    weather = await get_weather_score()

    try:
        if req.to_station and req.via_station:
            # Three-station graph traversal: from → via → to
            direct_result = run_cypher("""
                MATCH (tr:Train)-[s1:STOPS_AT]->(st1:Station),
                      (tr)-[s2:STOPS_AT]->(st2:Station),
                      (tr)-[s3:STOPS_AT]->(st3:Station)
                WHERE st1.name CONTAINS $from_station
                  AND st2.name CONTAINS $via_station
                  AND st3.name CONTAINS $to_station
                  AND s1.sequence < s2.sequence
                  AND s2.sequence < s3.sequence
                RETURN DISTINCT
                       tr.number AS number,  tr.name AS name,
                       tr.origin AS origin,  tr.destination AS dest,
                       s1.time   AS depart,  s3.time AS arrive,
                       s2.time   AS via_time,
                       tr.line   AS line,    tr.type AS type
                ORDER BY s1.time LIMIT 20
            """, {
                "from_station": req.from_station,
                "via_station":  req.via_station,
                "to_station":   req.to_station,
            })
            reverse_result = []

        elif req.to_station:
            # Direct: from_station → to_station (correct sequence)
            direct_result = run_cypher("""
                MATCH (tr:Train)-[s1:STOPS_AT]->(st1:Station),
                      (tr)-[s2:STOPS_AT]->(st2:Station)
                WHERE st1.name CONTAINS $from_station
                  AND st2.name CONTAINS $to_station
                  AND s1.sequence < s2.sequence
                RETURN tr.number AS number, tr.name AS name,
                       tr.origin AS origin, tr.destination AS dest,
                       s1.time   AS depart, s2.time AS arrive,
                       st1.name  AS depart_station, st2.name AS arrive_station,
                       tr.line   AS line,   tr.type AS type
                ORDER BY s1.time LIMIT 30
            """, {"from_station": req.from_station, "to_station": req.to_station})

            # Reverse: trains going to_station → from_station (opposite direction)
            reverse_result = run_cypher("""
                MATCH (tr:Train)-[s1:STOPS_AT]->(st1:Station),
                      (tr)-[s2:STOPS_AT]->(st2:Station)
                WHERE st1.name CONTAINS $to_station
                  AND st2.name CONTAINS $from_station
                  AND s1.sequence < s2.sequence
                RETURN tr.number AS number, tr.name AS name,
                       tr.origin AS origin, tr.destination AS dest,
                       s1.time   AS depart, s2.time AS arrive,
                       st1.name  AS depart_station, st2.name AS arrive_station,
                       tr.line   AS line,   tr.type AS type
                ORDER BY s1.time LIMIT 30
            """, {"from_station": req.from_station, "to_station": req.to_station})
        else:
            direct_result = run_cypher("""
                MATCH (tr:Train)-[s:STOPS_AT]->(st:Station)
                WHERE st.name CONTAINS $station
                RETURN DISTINCT
                       tr.number AS number, tr.name AS name,
                       tr.origin AS origin, tr.destination AS dest,
                       s.time    AS depart, tr.arrive AS arrive,
                       tr.line   AS line,   tr.type AS type
                ORDER BY s.time LIMIT 20
            """, {"station": req.from_station})
            reverse_result = []

    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {e}")

    if not direct_result and not reverse_result:
        raise HTTPException(status_code=404, detail="No trains found for this route")

    now = datetime.now()

    def dedup_rows(rows):
        """Keep only the first (earliest) result per train number."""
        seen = {}
        for row in rows:
            num = row["number"]
            if num not in seen:
                seen[num] = row
        return list(seen.values())

    direct_result  = dedup_rows(direct_result)
    reverse_result = dedup_rows(reverse_result)

    async def build_train_list(rows, is_reverse):
        trains = []
        for row in rows:
            train = dict(row)
            badge = await compute_crowd_badge(
                train["number"], train["line"], train["origin"],
                train["depart"], weather
            )
            trains.append({**train, "is_reverse": is_reverse, **badge})
        trains.sort(key=lambda t: t["depart"])
        return trains

    direct_trains  = await build_train_list(direct_result, False)
    reverse_trains = await build_train_list(reverse_result, True)

    return {
        "from_station":   req.from_station,
        "to_station":     req.to_station,
        "via_station":    req.via_station,
        "direct_trains":  direct_trains,
        "reverse_trains": reverse_trains,
        "total_direct":   len(direct_trains),
        "total_reverse":  len(reverse_trains),
        "total":          len(direct_trains) + len(reverse_trains),
        "weather":        weather,
        "timestamp":      now.isoformat(),
    }


# ══════════════════════════════════════════════════════════════════════════════
# TRAIN STOPS — returns all stops for a given train number
# ══════════════════════════════════════════════════════════════════════════════
@app.get("/api/trains/{train_number}/stops")
async def get_train_stops(train_number: str):
    try:
        result = run_cypher("""
            MATCH (tr:Train {number: $tn})-[s:STOPS_AT]->(st:Station)
            RETURN st.name AS station, s.time AS time, s.sequence AS seq
            ORDER BY s.sequence
        """, {"tn": train_number})
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {e}")

    if not result:
        raise HTTPException(status_code=404, detail=f"No stops found for train {train_number}")

    stops = [{"station": r["station"], "time": r["time"], "sequence": r["seq"]} for r in result]
    return {"train_number": train_number, "stops": stops, "total": len(stops)}


# ══════════════════════════════════════════════════════════════════════════════
# PREDICT
# ══════════════════════════════════════════════════════════════════════════════
@app.post("/api/trains/predict")
async def predict_trains(req: PredictRequest):
    try:
        travel_h, travel_m = map(int, req.travel_time.split(":"))
    except Exception:
        raise HTTPException(status_code=400, detail="travel_time must be HH:MM")

    ref_date       = datetime.strptime(req.date, "%Y-%m-%d") if req.date else datetime.now()
    wd             = ref_date.weekday()
    month          = ref_date.month
    day_type       = "sunday" if wd == 6 else ("saturday" if wd == 5 else "weekday")
    travel_minutes = travel_h * 60 + travel_m
    weather        = await get_weather_score()

    if req.via_station:
        cypher = """
            MATCH (tr:Train)-[s1:STOPS_AT]->(st1:Station),
                  (tr)-[s2:STOPS_AT]->(st2:Station),
                  (tr)-[s3:STOPS_AT]->(st3:Station)
            WHERE st1.name CONTAINS $from_station
              AND st2.name CONTAINS $via_station
              AND st3.name CONTAINS $to_station
              AND s1.sequence < s2.sequence
              AND s2.sequence < s3.sequence
            RETURN DISTINCT
                   tr.number AS number, tr.name AS name,
                   tr.origin AS origin, tr.destination AS dest,
                   s1.time   AS depart, s3.time AS arrive,
                   tr.line   AS line,   tr.type AS type
            ORDER BY s1.time
        """
        params = {"from_station": req.from_station,
                  "via_station":  req.via_station,
                  "to_station":   req.to_station}
    else:
        cypher = """
            MATCH (tr:Train)-[s1:STOPS_AT]->(st1:Station),
                  (tr)-[s2:STOPS_AT]->(st2:Station)
            WHERE st1.name CONTAINS $from_station
              AND st2.name CONTAINS $to_station
              AND s1.sequence < s2.sequence
            RETURN tr.number AS number, tr.name AS name,
                   tr.origin AS origin, tr.destination AS dest,
                   s1.time   AS depart, s2.time AS arrive,
                   tr.line   AS line,   tr.type AS type
            ORDER BY s1.time
        """
        params = {"from_station": req.from_station, "to_station": req.to_station}

    try:
        result = run_cypher(cypher, params)
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {e}")

    if not result:
        raise HTTPException(status_code=404, detail="No trains found for this route")

    # Deduplicate by train number (CONTAINS can match multiple station variants)
    seen = {}
    for row in result:
        num = row["number"]
        if num not in seen:
            seen[num] = row
    result = list(seen.values())

    trains_out = []
    for row in result:
        train        = dict(row)
        dep_h, dep_m = map(int, train["depart"].split(":"))
        diff         = abs(dep_h * 60 + dep_m - travel_minutes)
        if diff > 90:
            continue

        hist  = get_historical_score(train["number"], day_type, dep_h)
        trend = get_trend_score(train["number"], day_type, dep_h)
        live  = get_live_review_score(train["number"], dep_h)
        ml    = get_ml_prediction(train["origin"], train["line"], dep_h, wd, month, train["number"])

        fused = compute_final_badge(
            hist["score"] if hist["total"] >= 4 else ml["score"],
            trend["score"],
            live["score"], live["has_data"],
            weather["condition"]
        )

        trains_out.append({
            **train,
            "minutes_from_requested": diff,
            "badge":        fused["badge"],
            "color":        fused["color"],
            "score":        fused["score"],
            "label":        CROWD_LABELS.get(fused["badge"], ""),
            "trend":        trend["trend"],
            "live_reports": live["total"],
            "weather":      weather["condition"],
        })

    if not trains_out:
        raise HTTPException(status_code=404,
                            detail=f"No trains within 90 min of {req.travel_time}")

    trains_out.sort(key=lambda t: t["depart"])

    return {
        "from_station": req.from_station,
        "to_station":   req.to_station,
        "via_station":  req.via_station,
        "travel_time":  req.travel_time,
        "date":         ref_date.strftime("%Y-%m-%d"),
        "day_type":     day_type,
        "weather":      weather,
        "total_trains": len(trains_out),
        "trains":       trains_out,
        "timestamp":    datetime.now().isoformat(),
    }


# ══════════════════════════════════════════════════════════════════════════════
# CROWD REPORT — live user submission
# Every report immediately feeds into the 20% live signal
# ══════════════════════════════════════════════════════════════════════════════
@app.post("/api/trains/report")
async def submit_report(req: CrowdReportRequest):
    if req.crowd_level not in ["RED", "YELLOW", "GREEN"]:
        raise HTTPException(status_code=400, detail="crowd_level must be RED, YELLOW, or GREEN")

    now         = datetime.now()
    wd          = now.weekday()
    day_type    = "sunday" if wd == 6 else ("saturday" if wd == 5 else "weekday")
    hour_bucket = f"{now.hour:02d}:00-{(now.hour+1)%24:02d}:00"

    try:
        result = run_cypher("""
            MATCH (tr:Train {number: $number})
            RETURN tr.name AS name, tr.line AS line,
                   tr.origin AS origin, tr.destination AS dest
        """, {"number": req.train_number})
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {e}")

    if not result:
        raise HTTPException(status_code=404, detail="Train not found")

    t = result[0]

    run_cypher("""
        CREATE (cr:CrowdReport {
            report_id:    $report_id,
            train_number: $train_number,
            train_name:   $name,
            line:         $line,
            origin:       $origin,
            destination:  $dest,
            timestamp:    $timestamp,
            day_type:     $day_type,
            hour_bucket:  $hour_bucket,
            crowd_level:  $crowd_level,
            user_hash:    $user_hash
        })
    """, {
        "report_id":    f"KR_LIVE_{int(now.timestamp())}",
        "train_number": req.train_number,
        "name":         t["name"],
        "line":         t["line"],
        "origin":       t["origin"],
        "dest":         t["dest"],
        "timestamp":    now.isoformat(),
        "day_type":     day_type,
        "hour_bucket":  hour_bucket,
        "crowd_level":  req.crowd_level,
        "user_hash":    req.user_id[:12],
    })

    # Recompute badge immediately with new report
    weather       = await get_weather_score()
    updated_hist  = get_historical_score(req.train_number, day_type, now.hour)
    updated_trend = get_trend_score(req.train_number, day_type, now.hour)
    updated_live  = get_live_review_score(req.train_number, now.hour)
    ml            = get_ml_prediction(t["origin"], t["line"], now.hour,
                                      wd, now.month, req.train_number)

    final = compute_final_badge(
        updated_hist["score"] if updated_hist["total"] >= 4 else ml["score"],
        updated_trend["score"],
        updated_live["score"], updated_live["has_data"],
        weather["condition"]
    )

    return {
        "success":        True,
        "report_id":      f"KR_LIVE_{int(now.timestamp())}",
        "message":        "Thank you! Your report is now live.",
        "updated_badge":  final["badge"],
        "updated_score":  final["score"],
        "live_reports":   updated_live["total"],
        "live_breakdown": updated_live.get("breakdown", {}),
    }


# ══════════════════════════════════════════════════════════════════════════════
# ML COMPARE — hourly heatmap for ML Insights panel
# ══════════════════════════════════════════════════════════════════════════════
@app.get("/api/trains/ml-compare/{train_number}")
async def ml_compare(train_number: str):
    now      = datetime.now()
    wd       = now.weekday()
    month    = now.month
    day_type = "sunday" if wd == 6 else ("saturday" if wd == 5 else "weekday")

    try:
        t_result = run_cypher("""
            MATCH (tr:Train {number: $num})
            RETURN tr.name AS name, tr.line AS line,
                   tr.origin AS origin, tr.destination AS dest
        """, {"num": train_number})
    except Exception:
        t_result = []

    train_name = t_result[0]["name"]   if t_result else "Unknown"
    line       = t_result[0]["line"]   if t_result else "ER_MAIN"
    origin     = t_result[0]["origin"] if t_result else "Howrah"
    dest       = t_result[0]["dest"]   if t_result else "Unknown"

    hourly = []
    for hour in range(24):
        hist       = get_historical_score(train_number, day_type, hour)
        hist_badge = hist["badge"] if hist["total"] >= 2 else "NO DATA"
        hist_score = hist["score"] if hist["total"] >= 2 else None
        ml         = get_ml_prediction(origin, line, hour, wd, month, train_number)
        ml_badge   = ml["badge"]
        agreement  = (hist_badge == ml_badge) if hist_badge != "NO DATA" else None
        verdict    = ("agree" if agreement is True else
                      "disagree" if agreement is False else "ml_only")

        hourly.append({
            "hour":             f"{hour:02d}:00",
            "historical_badge": hist_badge,
            "historical_score": hist_score,
            "historical_total": hist["total"],
            "ml_badge":         ml_badge,
            "ml_score":         ml["score"],
            "ml_confidence":    ml["confidence"],
            "ml_probabilities": ml["probabilities"],
            "agreement":        agreement,
            "verdict":          verdict,
        })

    has_data  = [h for h in hourly if h["historical_badge"] != "NO DATA"]
    agree_pct = round(
        sum(1 for h in has_data if h["agreement"]) / len(has_data) * 100
    ) if has_data else 0

    # Find current hour's prediction for quick summary
    current_hour = now.hour
    current_pred = hourly[current_hour]

    return {
        "train_number":  train_number,
        "train_name":    train_name,
        "line":          line,
        "origin":        origin,
        "destination":   dest,
        "day_type":      day_type,
        "date":          now.strftime("%Y-%m-%d"),
        "agree_pct":     agree_pct,
        "current_hour":  current_pred,
        "hourly":        hourly,
    }


# ══════════════════════════════════════════════════════════════════════════════
# STATS
# ══════════════════════════════════════════════════════════════════════════════
@app.get("/api/stats")
def get_stats():
    try:
        crowd_dist = run_cypher("""
            MATCH (cr:CrowdReport)
            RETURN cr.crowd_level AS level, count(*) AS total ORDER BY total DESC
        """)
        top_trains = run_cypher("""
            MATCH (cr:CrowdReport)
            WHERE cr.crowd_level = 'RED'
            RETURN cr.train_name AS train, count(*) AS red_reports
            ORDER BY red_reports DESC LIMIT 5
        """)
        return {
            "crowd_distribution":  {row["level"]: row["total"] for row in crowd_dist},
            "most_crowded_trains": [{"train": r["train"], "red_reports": r["red_reports"]}
                                    for r in top_trains],
            "total_reports": sum(row["total"] for row in crowd_dist),
        }
    except Exception as e:
        return {"crowd_distribution": {}, "most_crowded_trains": [],
                "total_reports": 0, "error": str(e)}


@app.get("/api/weather")
async def get_weather():
    return await get_weather_score()
@app.get("/portal.html")
async def serve_portal():
    return FileResponse(str(_PROJECT_ROOT / "portal.html"), media_type="text/html")

@app.get("/index.html") 
async def serve_index():
    return FileResponse(str(_PROJECT_ROOT / "index.html"), media_type="text/html")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)