"""
Scrape ALL missing Sealdah division suburban trains:
- 33xxx: Barasat/Bangaon/Hasanabad/Dattapukur/Habra/Gobardanga line
- 318xx: Krishnanagar City Jn line
- 317xx: NH-RHA, RHA-KNJ, RHA-Gede, RHA-Lalgola, RHA-STB branch trains
- 322xx: Dankuni trains
- 30xxx: Majerhat-Madhyamgram through trains
- 31xxx: Missing SDAH trains (extra Shantipur/Ranaghat/Naihati/BP)
- 34xxx: Southern division (Diamond Harbour, Canning, Sonarpur, Budge Budge, etc.)
- 33111: Biman Bandar

Covers both DOWN (odd) and UP (even) directions.
"""
import json, time, re, requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
    "Referer": "https://erail.in/",
}

# Build comprehensive candidate list
ALL_CANDIDATES = set()

# 33xxx: Barasat/Bangaon/Hasanabad/Dattapukur/Habra/Gobardanga
for n in range(33111, 33900):
    ALL_CANDIDATES.add(str(n))

# 318xx: Krishnanagar
for n in range(31801, 31870):
    ALL_CANDIDATES.add(str(n))

# 317xx: Branch trains
for n in range(31711, 31800):
    ALL_CANDIDATES.add(str(n))

# 319xx: Gede trains
for n in range(31901, 31950):
    ALL_CANDIDATES.add(str(n))

# 322xx: Dankuni
for n in range(32201, 32260):
    ALL_CANDIDATES.add(str(n))

# 30xxx: Through trains (Majerhat-Madhyamgram etc.)
for n in range(30111, 30400):
    ALL_CANDIDATES.add(str(n))

# Missing 31xxx SDAH trains (extra Shantipur, Ranaghat, Naihati, BP)
for n in range(31431, 31500):
    ALL_CANDIDATES.add(str(n))
for n in range(31531, 31650):
    ALL_CANDIDATES.add(str(n))

# 34xxx: Southern Sealdah (Diamond Harbour, Canning, Sonarpur, Budge Budge, etc.)
for n in range(34111, 34900):
    ALL_CANDIDATES.add(str(n))

def parse_erail(raw_text, train_number):
    try:
        for line in raw_text.strip().split("\n"):
            if train_number in line:
                parts = line.strip().split("~")
                for i, p in enumerate(parts):
                    if p.replace("^", "").strip() == train_number:
                        name      = parts[i+1].strip()
                        origin    = parts[i+2].strip()
                        orig_code = parts[i+3].strip()
                        dest      = parts[i+4].strip()
                        dest_code = parts[i+5].strip()
                        depart    = parts[i+10].strip().replace(".", ":")
                        arrive    = parts[i+11].strip().replace(".", ":")
                        codes = {orig_code, dest_code}
                        if codes & {"SDAH", "BNXR", "BT", "HNB", "DTK", "BGN", "BNBA", "DDC", "MMG"}:
                            line_name = "ER_SEALDAH"
                        elif codes & {"HWH"}:
                            line_name = "ER_MAIN"
                        else:
                            line_name = "ER_SEALDAH"
                        return {
                            "number": train_number, "name": name,
                            "origin": origin, "origin_code": orig_code,
                            "dest": dest, "dest_code": dest_code,
                            "depart": depart, "arrive": arrive,
                            "duration": depart, "line": line_name,
                            "type": "LOCAL", "stops": {},
                        }
    except Exception:
        pass
    return None


def scrape_stops(train_number, session):
    url = f"https://www.confirmtkt.com/train-schedule/{train_number}"
    try:
        r = session.get(url, headers={
            "User-Agent": HEADERS["User-Agent"], "Accept": "text/html",
        }, timeout=20)
        if r.status_code != 200:
            return None
        soup = BeautifulSoup(r.text, "html.parser")
        stops = {}
        for row in soup.find_all("tr"):
            cells = row.find_all("td")
            if len(cells) < 6:
                continue
            cell_texts = [c.get_text(strip=True) for c in cells]
            try:
                int(cell_texts[0])
            except (ValueError, IndexError):
                continue
            m = re.match(r"(.+?)\s*-\s*([A-Z0-9]+)\s*$", cell_texts[1])
            if not m:
                continue
            station_name = m.group(1).strip()
            arrival = cell_texts[2]
            departure = cell_texts[3]
            stop_time = arrival if departure == "End" else departure
            stops[station_name] = stop_time
        return stops if len(stops) >= 2 else None
    except Exception:
        return None


def main():
    with open("kolkata_trains.json", "r", encoding="utf-8") as f:
        trains = json.load(f)

    existing = {t["number"] for t in trains}
    candidates = sorted(ALL_CANDIDATES - existing)
    print(f"Existing: {len(trains)} trains")
    print(f"Candidates to check: {len(candidates)}")

    # Phase 1: Find trains on erail.in
    session = requests.Session()
    try:
        session.get("https://erail.in/", headers=HEADERS, timeout=10)
    except Exception:
        pass

    new_trains = []
    found = 0
    for i, number in enumerate(candidates):
        if i % 100 == 0 and i > 0:
            pct = round(i / len(candidates) * 100)
            print(f"  [{pct}%] checked {i}/{len(candidates)}, found {found}")
        url = f"https://erail.in/rail/getTrains.aspx?TrainNo={number}&DataSource=0&Language=0&Cache=true"
        try:
            resp = session.get(url, headers=HEADERS, timeout=15)
            if resp.status_code == 200 and resp.text.strip():
                train = parse_erail(resp.text, number)
                if train:
                    new_trains.append(train)
                    found += 1
                    print(f"  {number} OK  {train['name'][:30]:30s}  {train['origin'][:15]:>15s} -> {train['dest']:<15s}")
        except Exception:
            pass
        time.sleep(0.6)

    print(f"\nPhase 1: {len(new_trains)} new trains found")

    # Phase 2: Get stops from confirmtkt
    if new_trains:
        print(f"\nPhase 2: Scraping stops for {len(new_trains)} trains...\n")
        session2 = requests.Session()
        real = fallback = 0
        for train in new_trains:
            number = train["number"]
            stops = scrape_stops(number, session2)
            if stops:
                train["stops"] = stops
                real += 1
                print(f"  {number} -> {len(stops)} stops")
            else:
                train["stops"] = {train["origin"]: train["depart"], train["dest"]: train["arrive"]}
                fallback += 1
                print(f"  {number} -> fallback 2 stops")
            time.sleep(0.8)
        print(f"\nStops: {real} real, {fallback} fallback")

    trains.extend(new_trains)

    with open("kolkata_trains.json", "w", encoding="utf-8") as f:
        json.dump(trains, f, indent=2, ensure_ascii=False)

    # Report
    barasat_bnr = sum(1 for t in trains
        if any("Bidhan" in s for s in t.get("stops", {}))
        and any("Barasat" in s for s in t.get("stops", {})))
    print(f"\n{'='*60}")
    print(f"Total trains now: {len(trains)}")
    print(f"Trains with BOTH Bidhan Nagar Road AND Barasat: {barasat_bnr}")
    
    # Show Barasat line summary 
    barasat = [t for t in trains if any("Barasat" in s for s in t.get("stops", {}))]
    print(f"Trains stopping at Barasat: {len(barasat)}")
    bnr = [t for t in trains if any("Bidhan" in s for s in t.get("stops", {}))]
    print(f"Trains stopping at BNR: {len(bnr)}")
    print(f"Saved -> kolkata_trains.json")


if __name__ == "__main__":
    main()
