import json
with open("kolkata_trains.json") as f:
    trains = json.load(f)

# Check 311xx series trains (Barasat/Bangaon line)
print("=== 311xx series trains ===")
for t in trains:
    num = t["number"]
    if num.startswith("311"):
        stops = list(t.get("stops", {}).keys())
        orig = t["origin"]; dest = t["dest"]
        has_bnr = "Bidhan Nagar Road" in stops
        has_bar = "Barasat" in stops
        print(f"{num} | {orig} -> {dest} | {len(stops)} stops | BNR:{has_bnr} BAR:{has_bar}")
        if len(stops) <= 10:
            print(f"  {' -> '.join(stops)}")

# Show the 7-stop express trains stops
print("\n=== Express Kalyani trains (7 stops) ===")
for t in trains:
    if t["number"] in ["31311", "31313"]:
        stops = t.get("stops", {})
        print(f"{t['number']}: {' -> '.join(stops.keys())}")

# Show the full 21-stop line stops
print("\n=== Local Kalyani trains (21 stops) - first few ===")
for t in trains:
    if t["number"] == "31315":
        stops = t.get("stops", {})
        print(f"{t['number']}: {' -> '.join(stops.keys())}")

# How many trains total on Sealdah line go through Dum Dum Jn?
ddj = sum(1 for t in trains if "Dum Dum Jn" in t.get("stops", {}))
print(f"\nTrains through Dum Dum Jn: {ddj}")

# Trains with Dum Dum but NOT Bidhan Nagar Road (express trains that skip BNR)
express_skip_bnr = []
for t in trains:
    stops = t.get("stops", {})
    if "Dum Dum Jn" in stops and "Bidhan Nagar Road" not in stops:
        if "Sealdah" in stops:
            express_skip_bnr.append(t["number"])
print(f"Express trains (Sealdah+DumDum but no BNR): {len(express_skip_bnr)}")
print(f"  {express_skip_bnr}")
