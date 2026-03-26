"""
KolkataRail — seed_neo4j.py
Seeds Neo4j with:
  - Train nodes (from kolkata_trains.json)
  - Station nodes (auto-derived from stops)
  - STOPS_AT relationships (train → each intermediate station)
  - CrowdReport nodes (50,000 seeded reports)
  - Indexes

Crowd distribution aligned with generate_crowd_data.py:
  - Train-specific RED/YELLOW flags
  - Direction-aware (into-city vs from-city)
  - Peak hours biased

Run:
    python seed_neo4j.py
"""

import os
import json
import random
import hashlib
from datetime import datetime, timedelta
from neo4j import GraphDatabase
from dotenv import load_dotenv

load_dotenv()
NEO4J_URI      = os.getenv("NEO4J_URI")
NEO4J_USER     = os.getenv("NEO4J_USER")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")

driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))

def run_cypher(query, params=None):
    with driver.session() as session:
        return list(session.run(query, params or {}))


# ══════════════════════════════════════════════════════════════════
# CROWD REPORT GENERATION — aligned with generate_crowd_data.py
# ══════════════════════════════════════════════════════════════════

_COMMUTER_HASHES = [
    hashlib.md5(f"commuter_{i}".encode()).hexdigest()[:12]
    for i in range(200)
]

# Same flag sets as generate_crowd_data.py
_RED_FLAG_TRAINS = {
    "37211","37213","37215","37217","37219","37221",
    "31211","31213","31215","31217",
    "37218","37220","37222","37224","37226",
    "31212","31214","31216",
    "37411","37413",
}

_YELLOW_FLAG_TRAINS = {
    "37223","37225","37227","37229",
    "31219","31221","31223",
    "37415","37417",
    "37251","37253",
}

_INTO_CITY_STATIONS = {
    "Bandel Jn","Burdwan","Ranaghat","Krishnanagar",
    "Barasat","Kharagpur","Kalyani","Barrackpore",
    "Naihati Jn","Dankuni","Singur","Gurap",
    "Krishnanagar City Jn","Kalyani Simanta","Ranaghat Jn",
    "Memari","Guskara","Katwa Jn","Ambika Kalna",
}

_FROM_CITY_STATIONS = {"Howrah Jn","Sealdah","Dum Dum","Dum Dum Jn","Shalimar"}


def get_crowd_distribution(train_number, line, origin, hour, day_type):
    """Same logic as generate_crowd_data.py — train-specific + direction-aware."""
    h = hour
    is_into_city = origin in _INTO_CITY_STATIONS
    is_from_city = origin in _FROM_CITY_STATIONS

    # Train-specific overrides (weekday peak hours only)
    is_peak = (6 <= h <= 10) or (16 <= h <= 20)
    if train_number in _RED_FLAG_TRAINS and day_type == "weekday":
        if is_peak:
            return {"RED": 80, "YELLOW": 15, "GREEN": 5}
        else:
            return {"RED": 15, "YELLOW": 35, "GREEN": 50}
    if train_number in _YELLOW_FLAG_TRAINS and day_type == "weekday":
        if is_peak:
            return {"RED": 18, "YELLOW": 62, "GREEN": 20}
        else:
            return {"RED": 8, "YELLOW": 30, "GREEN": 62}

    if day_type == "sunday":
        return {"RED": 4, "YELLOW": 18, "GREEN": 78}
    if day_type == "saturday":
        if 9 <= h <= 12:
            return {"RED": 15, "YELLOW": 45, "GREEN": 40}
        return {"RED": 6, "YELLOW": 30, "GREEN": 64}

    # Weekday direction-aware
    if is_into_city:
        if 7 <= h <= 9:   return {"RED": 72, "YELLOW": 22, "GREEN": 6}
        if h == 10:        return {"RED": 35, "YELLOW": 45, "GREEN": 20}
        if h == 6:         return {"RED": 30, "YELLOW": 42, "GREEN": 28}
        if 17 <= h <= 19:  return {"RED": 25, "YELLOW": 45, "GREEN": 30}
        return {"RED": 10, "YELLOW": 30, "GREEN": 60}

    if is_from_city:
        if 17 <= h <= 19:  return {"RED": 68, "YELLOW": 24, "GREEN": 8}
        if h == 20:        return {"RED": 38, "YELLOW": 40, "GREEN": 22}
        if 7 <= h <= 9:    return {"RED": 20, "YELLOW": 42, "GREEN": 38}
        return {"RED": 10, "YELLOW": 32, "GREEN": 58}

    if line == "ER_SEALDAH":
        if 7 <= h <= 9:    return {"RED": 55, "YELLOW": 32, "GREEN": 13}
        if 17 <= h <= 19:  return {"RED": 50, "YELLOW": 35, "GREEN": 15}
        return {"RED": 12, "YELLOW": 35, "GREEN": 53}

    if line in ("ER_MAIN", "ER_CHORD"):
        if 7 <= h <= 9:    return {"RED": 50, "YELLOW": 35, "GREEN": 15}
        if 17 <= h <= 19:  return {"RED": 45, "YELLOW": 38, "GREEN": 17}
        return {"RED": 10, "YELLOW": 33, "GREEN": 57}

    if 7 <= h <= 9 or 17 <= h <= 19:
        return {"RED": 40, "YELLOW": 38, "GREEN": 22}
    return {"RED": 10, "YELLOW": 30, "GREEN": 60}


def weighted_choice(dist):
    return random.choices(list(dist.keys()), weights=list(dist.values()), k=1)[0]


def generate_reports(all_trains, n=50000):
    reports    = []
    start_date = datetime(2025, 12, 1)
    end_date   = datetime(2026, 2, 28)
    total_days = (end_date - start_date).days

    # Pre-compute journey hours for each train from its stops
    train_journey_hours = {}
    for t in all_trains:
        stops = t.get("stops", {})
        hours = set()
        if isinstance(stops, dict):
            for time_val in stops.values():
                try:
                    hours.add(int(time_val.split(":")[0]))
                except Exception:
                    pass
        if not hours:
            hours.add(int(t["depart"].split(":")[0]))
        train_journey_hours[t["number"]] = sorted(hours)

    # Weight RED/YELLOW flagged trains higher (aligned with generate_crowd_data.py)
    train_weights = []
    for t in all_trains:
        if t["number"] in _RED_FLAG_TRAINS:
            w = 5.0
        elif t["number"] in _YELLOW_FLAG_TRAINS:
            w = 3.0
        else:
            h = int(t["depart"].split(":")[0])
            w = 4.0 if (7 <= h <= 10 or 17 <= h <= 20) else 2.0
        train_weights.append(w)

    for i in range(n):
        while True:
            days_offset = random.randint(0, total_days)
            report_date = start_date + timedelta(days=days_offset)
            wd = report_date.weekday()
            if wd < 5:                                   break
            elif wd == 5 and random.random() < 0.55:    break
            elif wd == 6 and random.random() < 0.25:    break

        day_type    = "sunday" if wd == 6 else ("saturday" if wd == 5 else "weekday")
        train       = random.choices(all_trains, weights=train_weights, k=1)[0]

        # Pick a random hour from the train's journey (not just departure)
        journey_hours = train_journey_hours[train["number"]]
        report_hour   = random.choice(journey_hours)
        report_min    = random.randint(0, 59)

        timestamp   = report_date.replace(
            hour=report_hour, minute=report_min,
            second=random.randint(0, 59)
        )
        hour_bucket = f"{report_hour:02d}:00-{(report_hour+1)%24:02d}:00"

        # Use train-specific distribution (aligned with generate_crowd_data.py)
        dist = get_crowd_distribution(
            train["number"], train["line"], train["origin"], report_hour, day_type
        )

        # Trend spike: last week of Feb, ER_MAIN weekday peak → extra RED
        if (report_date >= datetime(2026, 2, 22)
                and train["line"] in ("ER_MAIN", "ER_SEALDAH")
                and day_type == "weekday"
                and (7 <= report_hour <= 10 or 17 <= report_hour <= 20)):
            dist = {
                "RED":    min(90, dist["RED"] + 20),
                "YELLOW": max(5,  dist["YELLOW"] - 10),
                "GREEN":  max(5,  dist["GREEN"] - 10),
            }

        reports.append({
            "report_id":    f"KR_{i:05d}",
            "train_number": train["number"],
            "train_name":   train["name"],
            "line":         train["line"],
            "origin":       train["origin"],
            "destination":  train["dest"],
            "timestamp":    timestamp.isoformat(),
            "day_type":     day_type,
            "hour_bucket":  hour_bucket,
            "crowd_level":  weighted_choice(dist),
            "user_hash":    random.choice(_COMMUTER_HASHES),
        })

    return reports


# ══════════════════════════════════════════════════════════════════
# SEED
# ══════════════════════════════════════════════════════════════════

def seed():
    with open("kolkata_trains.json") as f:
        all_trains = json.load(f)
    print(f"Loaded {len(all_trains)} trains\n")

    # ── Clear ──
    print("Clearing old data...")
    run_cypher("MATCH (n) DETACH DELETE n")
    print("  Cleared.")

    # ── Indexes ──
    print("\nCreating indexes...")
    for idx in [
        "CREATE INDEX train_number IF NOT EXISTS FOR (t:Train)       ON (t.number)",
        "CREATE INDEX train_line   IF NOT EXISTS FOR (t:Train)       ON (t.line)",
        "CREATE INDEX train_depart IF NOT EXISTS FOR (t:Train)       ON (t.depart)",
        "CREATE INDEX train_origin IF NOT EXISTS FOR (t:Train)       ON (t.origin)",
        "CREATE INDEX train_dest   IF NOT EXISTS FOR (t:Train)       ON (t.destination)",
        "CREATE INDEX station_name IF NOT EXISTS FOR (s:Station)     ON (s.name)",
        "CREATE INDEX crowd_train  IF NOT EXISTS FOR (c:CrowdReport) ON (c.train_number)",
        "CREATE INDEX crowd_day    IF NOT EXISTS FOR (c:CrowdReport) ON (c.day_type)",
        "CREATE INDEX crowd_hour   IF NOT EXISTS FOR (c:CrowdReport) ON (c.hour_bucket)",
        "CREATE INDEX crowd_ts     IF NOT EXISTS FOR (c:CrowdReport) ON (c.timestamp)",
    ]:
        run_cypher(idx)
    print("  Done.")

    # ── Train nodes ──
    print(f"\nCreating {len(all_trains)} Train nodes...")
    train_rows = [{
        "number": t["number"],
        "name":   t["name"],
        "line":   t["line"],
        "type":   t.get("type", "LOCAL"),
        "origin": t["origin"],
        "dest":   t["dest"],
        "depart": t["depart"],
        "arrive": t["arrive"],
    } for t in all_trains]

    for i in range(0, len(train_rows), 200):
        chunk = train_rows[i:i+200]
        run_cypher("""
            UNWIND $trains AS t
            MERGE (tr:Train {number: t.number})
            SET tr.name        = t.name,
                tr.line        = t.line,
                tr.type        = t.type,
                tr.origin      = t.origin,
                tr.destination = t.dest,
                tr.depart      = t.depart,
                tr.arrive      = t.arrive
        """, {"trains": chunk})
        print(f"  ... {i+1}-{min(i+200, len(train_rows))}")

    # ── Station nodes + STOPS_AT ──
    print(f"\nBuilding stop rows from trains...")
    stop_rows = []
    for train in all_trains:
        stops = train.get("stops", {})
        if not stops:
            stops = {train["origin"]: train["depart"], train["dest"]: train["arrive"]}
        for seq, (station, time) in enumerate(stops.items(), 1):
            stop_rows.append({
                "number":   train["number"],
                "station":  station,
                "time":     time,
                "sequence": seq,
                "line":     train["line"],
            })

    all_station_names = list({row["station"] for row in stop_rows})
    print(f"  {len(all_station_names)} unique stations derived")

    print(f"  Creating Station nodes...")
    for i in range(0, len(all_station_names), 200):
        chunk = [{"name": s} for s in all_station_names[i:i+200]]
        run_cypher("""
            UNWIND $stations AS s
            MERGE (st:Station {name: s.name})
        """, {"stations": chunk})

    print(f"  Creating {len(stop_rows)} STOPS_AT relationships...")
    for i in range(0, len(stop_rows), 500):
        chunk = stop_rows[i:i+500]
        run_cypher("""
            UNWIND $stops AS s
            MATCH (tr:Train   {number: s.number})
            MATCH (st:Station {name:   s.station})
            MERGE (tr)-[r:STOPS_AT {sequence: s.sequence}]->(st)
            SET r.time = s.time, r.line = s.line
        """, {"stops": chunk})
        print(f"  ... stops {i+1}-{min(i+500, len(stop_rows))}")

    # ── CrowdReports ──
    print(f"\nGenerating 50,000 crowd reports...")
    reports = generate_reports(all_trains, n=50000)
    red    = sum(1 for r in reports if r["crowd_level"] == "RED")
    yellow = sum(1 for r in reports if r["crowd_level"] == "YELLOW")
    green  = sum(1 for r in reports if r["crowd_level"] == "GREEN")
    print(f"  RED={red}  YELLOW={yellow}  GREEN={green}")

    print(f"  Inserting reports...")
    for i in range(0, len(reports), 500):
        chunk = reports[i:i+500]
        run_cypher("""
            UNWIND $reports AS r
            CREATE (cr:CrowdReport {
                report_id:    r.report_id,
                train_number: r.train_number,
                train_name:   r.train_name,
                line:         r.line,
                origin:       r.origin,
                destination:  r.destination,
                timestamp:    r.timestamp,
                day_type:     r.day_type,
                hour_bucket:  r.hour_bucket,
                crowd_level:  r.crowd_level,
                user_hash:    r.user_hash
            })
        """, {"reports": chunk})
        print(f"  ... {i+1}-{min(i+500, len(reports))}")

    # ── Verification ──
    print("\n── Verification ──")
    print(f"  Trains:       {run_cypher('MATCH (t:Train) RETURN count(t) AS c')[0]['c']}")
    print(f"  Stations:     {run_cypher('MATCH (s:Station) RETURN count(s) AS c')[0]['c']}")
    print(f"  STOPS_AT:     {run_cypher('MATCH ()-[r:STOPS_AT]->() RETURN count(r) AS c')[0]['c']}")
    print(f"  CrowdReports: {run_cypher('MATCH (c:CrowdReport) RETURN count(c) AS c')[0]['c']}")

    lines = run_cypher("MATCH (t:Train) RETURN t.line AS line, count(t) AS total ORDER BY t.line")
    print(f"\n  Trains per line:")
    for row in lines:
        print(f"    {row['line']:15s}: {row['total']}")

    dist = run_cypher("MATCH (c:CrowdReport) RETURN c.crowd_level AS level, count(c) AS total ORDER BY total DESC")
    print(f"\n  Crowd distribution:")
    for row in dist:
        print(f"    {row['level']:8s}: {row['total']}")

    print("\n✅ Seed complete!")
    driver.close()


if __name__ == "__main__":
    seed()