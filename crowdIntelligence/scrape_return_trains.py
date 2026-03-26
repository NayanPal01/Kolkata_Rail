"""
Scrape ALL return (UP/even-numbered) trains from erail.in + confirmtkt.com
and add them to kolkata_trains.json.
"""
import json
import time
import re
import requests
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor, as_completed

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
    "Referer": "https://erail.in/",
}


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
                        duration  = parts[i+10].strip()

                        # Determine line
                        codes = {orig_code, dest_code}
                        if codes & {"HWH", "SHM"}:
                            if codes & {"DDJ", "SRC"}:
                                line_name = "CIRCULAR"
                            elif codes & {"KGP", "MDN"}:
                                line_name = "SER_MAIN"
                            elif codes & {"KWAE", "BDC"}:
                                line_name = "ER_CHORD"
                            else:
                                line_name = "ER_MAIN"
                        elif codes & {"SDAH", "BNXR"}:
                            line_name = "ER_SEALDAH"
                        elif codes & {"KGP"}:
                            line_name = "SER_MAIN"
                        elif codes & {"DDJ"}:
                            line_name = "CIRCULAR"
                        else:
                            line_name = "ER_MAIN"

                        return {
                            "number":      train_number,
                            "name":        name,
                            "origin":      origin,
                            "origin_code": orig_code,
                            "dest":        dest,
                            "dest_code":   dest_code,
                            "depart":      depart,
                            "arrive":      arrive,
                            "duration":    duration,
                            "line":        line_name,
                            "type":        "LOCAL",
                            "stops":       {},
                        }
    except Exception:
        pass
    return None


def fetch_erail(number, session):
    url = f"https://erail.in/rail/getTrains.aspx?TrainNo={number}&DataSource=0&Language=0&Cache=true"
    try:
        resp = session.get(url, headers=HEADERS, timeout=15)
        if resp.status_code == 200 and resp.text.strip():
            return parse_erail(resp.text, number)
    except Exception:
        pass
    return None


def scrape_stops_confirmtkt(train_number, session):
    url = f"https://www.confirmtkt.com/train-schedule/{train_number}"
    try:
        r = session.get(url, headers={
            "User-Agent": HEADERS["User-Agent"],
            "Accept": "text/html",
        }, timeout=20)
        if r.status_code != 200:
            return None

        soup = BeautifulSoup(r.text, "html.parser")
        stops = {}
        rows = soup.find_all("tr")
        for row in rows:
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
    with open("kolkata_trains.json", "r") as f:
        trains = json.load(f)

    existing = {t["number"] for t in trains}

    # Compute return train numbers (even = existing odd + 1)
    return_numbers = []
    for t in trains:
        ret = str(int(t["number"]) + 1)
        if ret not in existing:
            return_numbers.append(ret)

    return_numbers = sorted(set(return_numbers))
    print(f"Loaded {len(trains)} trains. Need {len(return_numbers)} return trains.\n")

    # ── Phase 1: Fetch from erail.in ──
    session = requests.Session()
    try:
        session.get("https://erail.in/", headers=HEADERS, timeout=10)
        print("Got erail.in cookies\n")
    except Exception:
        print("Skipped erail.in homepage\n")

    new_trains = []
    failed = []
    total = len(return_numbers)

    for i, number in enumerate(return_numbers):
        print(f"[{i+1}/{total}] {number}...", end=" ", flush=True)
        train = fetch_erail(number, session)
        if train:
            new_trains.append(train)
            orig = train["origin"]
            dest = train["dest"]
            dep = train["depart"]
            print(f"OK {train['name'][:25]:25s} {orig[:15]:>15s} -> {dest[:15]:<15s} {dep}")
        else:
            failed.append(number)
            print("x")
        time.sleep(1.0)

    print(f"\n{'='*60}")
    print(f"Phase 1: {len(new_trains)} found, {len(failed)} not found")

    # ── Phase 2: Get stops from confirmtkt.com ──
    if new_trains:
        print(f"\nPhase 2: Scraping stops from confirmtkt.com...\n")
        session2 = requests.Session()
        stops_ok = 0
        stops_fail = 0

        for i, train in enumerate(new_trains):
            number = train["number"]
            print(f"[{i+1}/{len(new_trains)}] {number} stops...", end=" ", flush=True)
            stops = scrape_stops_confirmtkt(number, session2)
            if stops:
                train["stops"] = stops
                stops_ok += 1
                n = len(stops)
                print(f"OK ({n} stops)")
            else:
                # Fallback: origin/dest only
                train["stops"] = {
                    train["origin"]: train["depart"],
                    train["dest"]: train["arrive"],
                }
                stops_fail += 1
                print("fallback (2 stops)")
            time.sleep(1.2)

        print(f"\nStops: {stops_ok} real, {stops_fail} fallback")

    # ── Merge ──
    trains.extend(new_trains)

    with open("kolkata_trains.json", "w") as f:
        json.dump(trains, f, indent=2)

    # ── Report ──
    down = [t for t in trains if int(t["number"]) % 2 == 1]
    up = [t for t in trains if int(t["number"]) % 2 == 0]
    print(f"\n{'='*60}")
    print(f"Total trains: {len(trains)}")
    print(f"  DOWN (outbound): {len(down)}")
    print(f"  UP   (return):   {len(up)}")

    # Show Kalyani return trains
    kly_ret = [t for t in trains if "Kalyani" in t.get("origin", "")]
    kly_ret.sort(key=lambda t: t["depart"])
    print(f"\nKalyani -> Sealdah return trains: {len(kly_ret)}")
    for t in kly_ret:
        n = len(t.get("stops", {}))
        print(f"  {t['number']} | {t['origin'][:20]:20s} -> {t['dest'][:15]:15s} | {t['depart']}-{t['arrive']} | {n} stops")

    from collections import Counter
    lines = Counter(t.get("line", "") for t in trains)
    print(f"\nLines:")
    for l, c in sorted(lines.items()):
        print(f"  {l}: {c}")

    print(f"\nSaved -> kolkata_trains.json")


if __name__ == "__main__":
    main()
