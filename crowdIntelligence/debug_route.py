import json
with open("kolkata_trains.json") as f:
    trains = json.load(f)

# Show stops for trains that go through Barasat
print("=== Sample train through Barasat ===")
for t in trains:
    stops = list(t.get("stops", {}).keys())
    if "Barasat" in stops:
        num = t["number"]; orig = t["origin"]; dest = t["dest"]
        print(f"{num} | {orig} -> {dest}")
        print(f"  Stops: {' -> '.join(stops)}")
        print()
        break

# Show stops for trains through Bidhan Nagar Road
print("=== Sample train through Bidhan Nagar Road ===")
for t in trains:
    stops = list(t.get("stops", {}).keys())
    if "Bidhan Nagar Road" in stops:
        num = t["number"]; orig = t["origin"]; dest = t["dest"]
        print(f"{num} | {orig} -> {dest}")
        print(f"  Stops: {' -> '.join(stops)}")
        print()
        break

# Count
barasat = sum(1 for t in trains if "Barasat" in t.get("stops", {}))
bnr = sum(1 for t in trains if "Bidhan Nagar Road" in t.get("stops", {}))
both_dd_bar = sum(1 for t in trains if "Barasat" in t.get("stops", {}) and "Dum Dum Jn" in t.get("stops", {}))
both_bnr_bar = sum(1 for t in trains if "Bidhan Nagar Road" in t.get("stops", {}) and "Barasat" in t.get("stops", {}))
print(f"Trains through Barasat: {barasat}")
print(f"Trains through Bidhan Nagar Road: {bnr}")
print(f"Trains with Barasat AND Dum Dum Jn: {both_dd_bar}")
print(f"Trains with Bidhan Nagar Road AND Barasat: {both_bnr_bar}")

# Check the express route Sealdah -> Barasat trains (311xx series)
print("\n=== Sealdah-Barasat/Bangaon trains ===")
for t in trains:
    if "Barasat" in t.get("stops", {}):
        stops = list(t.get("stops", {}).keys())
        num = t["number"]; orig = t["origin"]; dest = t["dest"]
        print(f"{num} | {orig} -> {dest} | stops: {len(stops)}")
