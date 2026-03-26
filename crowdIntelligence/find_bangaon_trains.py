"""
Find all trains between Sealdah and Barasat/Bangaon using erail.in station search.
Also try specific number ranges we haven't explored.
"""
import requests, re, time, json

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
    "Referer": "https://erail.in/",
}

session = requests.Session()
session.get("https://erail.in/", headers=HEADERS, timeout=10)

# ── 1. Try station-to-station search ──
print("=" * 60)
print("Station-to-station search for Sealdah ↔ Barasat trains")
print("=" * 60)

pairs = [
    ("SDAH", "BST"),   # Sealdah → Barasat
    ("SDAH", "BNXR"),  # Sealdah → Bangaon
    ("BST", "SDAH"),   # Barasat → Sealdah (return)
    ("BNXR", "SDAH"),  # Bangaon → Sealdah
]

found_numbers = set()
for fr, to in pairs:
    url = f"https://erail.in/rail/getTrains.aspx?Station_From={fr}&Station_To={to}&DataSource=0&Language=0&Cache=true"
    try:
        resp = session.get(url, headers=HEADERS, timeout=15)
        text = resp.text.strip()
        if text:
            # Parse all train numbers from the response
            # erail format: number~name~orig~origcode~dest~destcode~...
            nums = re.findall(r'\b(\d{5})\b', text)
            # Filter to likely suburban numbers
            suburban = [n for n in nums if n.startswith(("3", "0"))]
            print(f"\n{fr} → {to}: found {len(suburban)} suburban train numbers")
            for n in suburban:
                found_numbers.add(n)
                # Try to parse train info
                for line in text.strip().split("\n"):
                    if n in line:
                        parts = line.split("~")
                        for i, p in enumerate(parts):
                            if p.replace("^", "").strip() == n:
                                try:
                                    name = parts[i+1].strip()
                                    orig = parts[i+2].strip()
                                    dest = parts[i+4].strip()
                                    dep = parts[i+10].strip().replace(".", ":")
                                    print(f"  {n} {name[:35]:35s} {orig} -> {dest} dep={dep}")
                                except IndexError:
                                    print(f"  {n} (parse error)")
                                break
        else:
            print(f"\n{fr} → {to}: empty response")
    except Exception as e:
        print(f"\n{fr} → {to}: error {e}")
    time.sleep(1)

# ── 2. Try specific unexplored number ranges ──
print("\n" + "=" * 60)
print("Trying specific unexplored number ranges")
print("=" * 60)

# Ranges we haven't explored yet for Bangaon line
extra_ranges = []
# 31711-31799 (possible Bangaon)
for n in range(31711, 31800):
    extra_ranges.append(str(n))
# 33xxx range
for n in range(33111, 33200):
    extra_ranges.append(str(n))
for n in range(33411, 33500):
    extra_ranges.append(str(n))
# 31813-31899
for n in range(31811, 31900):
    extra_ranges.append(str(n))

# Load existing
existing = set()
with open("kolkata_trains.json", "r", encoding="utf-8") as f:
    data = json.load(f)
    existing = {t["number"] for t in data}

extra_ranges = [n for n in extra_ranges if n not in existing]
print(f"Checking {len(extra_ranges)} candidate numbers...")

for i, number in enumerate(extra_ranges):
    url = f"https://erail.in/rail/getTrains.aspx?TrainNo={number}&DataSource=0&Language=0&Cache=true"
    try:
        resp = session.get(url, headers=HEADERS, timeout=15)
        if resp.status_code == 200 and resp.text.strip():
            text = resp.text
            for line in text.strip().split("\n"):
                if number in line:
                    parts = line.split("~")
                    for j, p in enumerate(parts):
                        if p.replace("^", "").strip() == number:
                            try:
                                name = parts[j+1].strip()
                                orig = parts[j+2].strip()
                                dest = parts[j+4].strip()
                                dep = parts[j+10].strip().replace(".", ":")
                                print(f"  {number} {name[:35]:35s} {orig} -> {dest} dep={dep}")
                                found_numbers.add(number)
                            except IndexError:
                                pass
                            break
    except Exception:
        pass
    time.sleep(0.7)
    if (i+1) % 50 == 0:
        print(f"  [{round((i+1)/len(extra_ranges)*100)}%] checked {i+1}/{len(extra_ranges)}")

print(f"\n{'='*60}")
print(f"Total unique train numbers found: {len(found_numbers)}")
print(f"Already in dataset: {len(found_numbers & existing)}")
print(f"NEW trains to add: {len(found_numbers - existing)}")
new_nums = sorted(found_numbers - existing)
if new_nums:
    print(f"New numbers: {new_nums}")
