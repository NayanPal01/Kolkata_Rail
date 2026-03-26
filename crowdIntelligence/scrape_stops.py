"""
KolkataRail — scrape_stops.py
Computes per-station stop times for all trains using cumulative
station distances (same approach as RailFlow's mumbai_timetable.py).

No scraping needed — uses known Kolkata suburban station sequences
and scales intermediate times based on actual train duration.

Run:
    python compute_stops.py
"""

import json

# ══════════════════════════════════════════════════════════════════
# STATION SEQUENCES — cumulative minutes from origin (SLOW train)
# ══════════════════════════════════════════════════════════════════

# ER MAIN LINE: Howrah → Bandel → Burdwan
ER_MAIN_CUMUL = [
    ("Howrah Jn", 0),
    ("Shalimar", 8),
    ("Santragachi Jn", 15),
    ("Andul", 22),
    ("Bargachia", 28),
    ("Champdani", 33),
    ("Chandannagar", 38),
    ("Chinsurah", 42),
    ("Bandel Jn", 48),
    ("Burdwan", 98),   # Bandel → Burdwan via main
]

# ER CHORD LINE: Howrah → Katwa via chord
ER_CHORD_CUMUL = [
    ("Howrah Jn", 0),
    ("Shalimar", 8),
    ("Santragachi Jn", 15),
    ("Andul", 22),
    ("Dankuni", 30),
    ("Singur", 42),
    ("Gurap", 52),
    ("Bandel Jn", 58),
    ("Ambika Kalna", 78),
    ("Katwa Jn", 105),
]

# ER SEALDAH MAIN LINE: Sealdah → Ranaghat / Krishnanagar
ER_SEALDAH_MAIN_CUMUL = [
    ("Sealdah", 0),
    ("Dum Dum Jn", 12),
    ("Barasat", 30),
    ("Ranaghat", 75),
    ("Krishnanagar City Jn", 110),
]

# ER SEALDAH NORTH LINE: Sealdah → Naihati → Barrackpore
ER_SEALDAH_NORTH_CUMUL = [
    ("Sealdah", 0),
    ("Dum Dum Jn", 12),
    ("Titagarh", 22),
    ("Barrackpore", 28),
    ("Naihati Jn", 42),
    ("Baidyabati", 50),
    ("Chandernagore", 57),
    ("Bandel Jn", 65),
]

# ER SEALDAH BRANCH: Sealdah → Kalyani Simanta / Lalgola
ER_SEALDAH_BRANCH_CUMUL = [
    ("Sealdah", 0),
    ("Dum Dum Jn", 12),
    ("Dum Dum", 14),
    ("Jessore Road", 18),
    ("Barasat", 30),
    ("Kalyani", 55),
    ("Kalyani Simanta", 65),
]

# SER MAIN LINE: Howrah → Kharagpur
SER_MAIN_CUMUL = [
    ("Howrah Jn", 0),
    ("Santragachi Jn", 15),
    ("Uluberia", 38),
    ("Bagnan", 52),
    ("Mecheda", 68),
    ("Panskura", 82),
    ("Kharagpur Jn", 120),
]

# CIRCULAR RAILWAY: Dum Dum → Dum Dum (loop)
CIRCULAR_CUMUL = [
    ("Dum Dum Jn", 0),
    ("Dunlop", 5),
    ("Noapara", 10),
    ("Belgachia", 18),
    ("Chitpur", 25),
    ("Dum Dum Jn", 90),
]

# ── Map line codes to their station sequences ─────────────────────
LINE_SEQUENCES = {
    "ER_MAIN":    ER_MAIN_CUMUL,
    "ER_CHORD":   ER_CHORD_CUMUL,
    "SER_MAIN":   SER_MAIN_CUMUL,
    "CIRCULAR":   CIRCULAR_CUMUL,
}

# Sealdah line has multiple branches — detect by destination
SEALDAH_SEQUENCES = [
    ER_SEALDAH_BRANCH_CUMUL,   # Kalyani / Lalgola branch
    ER_SEALDAH_NORTH_CUMUL,    # Naihati / Barrackpore / Bandel
    ER_SEALDAH_MAIN_CUMUL,     # Ranaghat / Krishnanagar
]


def get_sealdah_sequence(origin, dest):
    """Pick the right Sealdah branch based on origin/destination."""
    branch_keywords = {
        "kalyani": ER_SEALDAH_BRANCH_CUMUL,
        "lalgola": ER_SEALDAH_BRANCH_CUMUL,
        "bangaon": ER_SEALDAH_BRANCH_CUMUL,
        "barasat": ER_SEALDAH_BRANCH_CUMUL,
        "naihati": ER_SEALDAH_NORTH_CUMUL,
        "barrackpore": ER_SEALDAH_NORTH_CUMUL,
        "bandel": ER_SEALDAH_NORTH_CUMUL,
        "ranaghat": ER_SEALDAH_MAIN_CUMUL,
        "krishnanagar": ER_SEALDAH_MAIN_CUMUL,
        "katwa": ER_SEALDAH_MAIN_CUMUL,
    }
    combined = (origin + " " + dest).lower()
    for keyword, seq in branch_keywords.items():
        if keyword in combined:
            return seq
    return ER_SEALDAH_MAIN_CUMUL  # default


def to_minutes(hhmm):
    h, m = map(int, hhmm.split(":"))
    return h * 60 + m


def from_minutes(total):
    total = total % (24 * 60)
    return f"{total // 60:02d}:{total % 60:02d}"


def compute_stops(train, sequence):
    """
    Compute per-station departure times by scaling cumulative
    reference minutes to the train's actual journey duration.
    """
    origin = train["origin"]
    dest   = train["dest"]
    depart = train["depart"]
    arrive = train["arrive"]

    dep_min = to_minutes(depart)
    arr_min = to_minutes(arrive)
    if arr_min <= dep_min:
        arr_min += 24 * 60  # crosses midnight

    actual_duration = arr_min - dep_min
    if actual_duration <= 0:
        return {origin: depart, dest: arrive}

    # Find origin and dest indices in sequence
    station_names = [s for s, _ in sequence]

    # Fuzzy match — station names may differ slightly
    def find_idx(name):
        name_lower = name.lower()
        for i, stn in enumerate(station_names):
            if stn.lower() == name_lower:
                return i
            # Partial match
            if name_lower in stn.lower() or stn.lower() in name_lower:
                return i
        return -1

    orig_idx = find_idx(origin)
    dest_idx = find_idx(dest)

    if orig_idx == -1 or dest_idx == -1:
        return {origin: depart, dest: arrive}

    if orig_idx > dest_idx:
        # Reverse direction
        route = list(reversed(sequence[dest_idx:orig_idx + 1]))
    else:
        route = sequence[orig_idx:dest_idx + 1]

    if len(route) < 2:
        return {origin: depart, dest: arrive}

    # Reference span
    ref_origin = route[0][1]
    ref_dest   = route[-1][1]
    ref_span   = abs(ref_dest - ref_origin)
    if ref_span == 0:
        return {origin: depart, dest: arrive}

    scale = actual_duration / ref_span

    stops = {}
    for station, ref_min in route:
        offset      = abs(ref_min - ref_origin) * scale
        station_min = dep_min + offset
        stops[station] = from_minutes(int(round(station_min)))

    # Force exact origin/dest (no rounding drift)
    stops[origin] = depart
    stops[dest]   = arrive

    return stops


def add_stops_to_all():
    try:
        with open("kolkata_trains.json") as f:
            trains = json.load(f)
        print(f"Loaded {len(trains)} trains\n")
    except FileNotFoundError:
        print("❌ kolkata_trains.json not found")
        return

    success = 0
    skipped = 0

    for train in trains:
        line   = train.get("line", "")
        origin = train.get("origin", "")
        dest   = train.get("dest", "")

        # Pick sequence
        if line == "ER_SEALDAH":
            sequence = get_sealdah_sequence(origin, dest)
        elif line in LINE_SEQUENCES:
            sequence = LINE_SEQUENCES[line]
        else:
            train["stops"] = {origin: train["depart"], dest: train["arrive"]}
            skipped += 1
            continue

        stops = compute_stops(train, sequence)

        if len(stops) >= 2:
            train["stops"] = stops
            success += 1
        else:
            train["stops"] = {origin: train["depart"], dest: train["arrive"]}
            skipped += 1

    with open("kolkata_trains.json", "w") as f:
        json.dump(trains, f, indent=2)

    print(f"✅ Computed stops for {success} trains")
    print(f"⚠️  Fallback (origin/dest only): {skipped} trains")
    print(f"\nSaved → kolkata_trains.json")

    # Preview a few
    print("\n── Sample stops preview ──")
    for train in trains[:3]:
        print(f"\n{train['number']} {train['name']} ({train['origin']} → {train['dest']})")
        for stn, t in list(train.get("stops", {}).items()):
            print(f"  {stn:30s} {t}")

    print("\nNext: run seed_neo4j.py")


if __name__ == "__main__":
    add_stops_to_all()