"""Quick check of current train data for Barasat/BNR gap analysis."""
import json

d = json.load(open("kolkata_trains.json", "r", encoding="utf-8"))
print(f"Total trains: {len(d)}")

# Trains with Barasat as stop
barasat = [t for t in d if any("Barasat" in s for s in t["stops"])]
print(f"\nTrains with Barasat stop: {len(barasat)}")
for t in barasat:
    stops = list(t["stops"].keys())
    print(f"  {t['number']} {t['name'][:35]:35s} stops={len(stops)}: {stops}")

# Trains with BNR
bnr = [t for t in d if any("Bidhan" in s for s in t["stops"])]
print(f"\nTrains with Bidhan Nagar Road stop: {len(bnr)}")
for t in bnr[:10]:
    stops = list(t["stops"].keys())
    print(f"  {t['number']} {t['name'][:35]:35s} stops={len(stops)}")

# Check what number ranges we have
nums = sorted(set(t["number"][:3] for t in d))
print(f"\nNumber prefixes: {nums}")
