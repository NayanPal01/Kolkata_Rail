"""Fix trains with only 2 stops by interpolating from reference pattern."""
import json

with open("kolkata_trains.json", "r") as f:
    trains = json.load(f)

# Station sequence (21 stops — full line)
FULL_STATIONS = [
    "Sealdah","Bidhan Nagar Road","Dum Dum Jn","Belgharia","Agarpara",
    "Sodpur","Khardaha","Titagarh","Barrackpore","Palta",
    "Ichhapur","Shyamnagar","Jagaddal","Kankinara","Naihati Jn",
    "Halisahar","Kanchrapara","Kalyani","Kalyani Silpanchal",
    "Kalyani Ghoshpara","Kalyani Simanta"
]
# Reference offsets in minutes from 31315 pattern
REF_OFFSETS = [0,8,12,17,20,23,27,30,34,37,40,44,48,50,61,65,69,74,77,80,92]

# Express route stations (fewer stops via Barasat)
EXPRESS_STATIONS = ["Sealdah","Dum Dum Jn","Barasat","Naihati Jn","Kanchrapara","Kalyani"]
EXPRESS_OFFSETS = [0, 12, 30, 55, 65, 75]

# Bidhannagar Road origin (31343)
BNXR_STATIONS = [
    "Bidhan Nagar Road","Dum Dum Jn","Belgharia","Agarpara","Sodpur",
    "Khardaha","Titagarh","Barrackpore","Palta","Ichhapur","Shyamnagar",
    "Jagaddal","Kankinara","Naihati Jn","Halisahar","Kanchrapara","Kalyani"
]
BNXR_OFFSETS = [0,4,9,12,15,19,22,26,29,32,36,40,42,53,57,61,69]


def interpolate_stops(depart_str, arrive_str, stations, ref_offsets):
    dh, dm = map(int, depart_str.split(":"))
    ah, am = map(int, arrive_str.split(":"))
    dep_min = dh * 60 + dm
    arr_min = ah * 60 + am
    if arr_min < dep_min:
        arr_min += 24 * 60
    total = arr_min - dep_min
    ref_total = ref_offsets[-1]
    stops = {}
    for stn, off in zip(stations, ref_offsets):
        scaled = dep_min + int(off * total / ref_total)
        h = (scaled // 60) % 24
        m = scaled % 60
        stops[stn] = f"{h:02d}:{m:02d}"
    return stops


for t in trains:
    if t["number"] == "31335":
        # 18:12-19:51, full 21 stops
        t["stops"] = interpolate_stops("18:12", "19:51", FULL_STATIONS, REF_OFFSETS)
        n = len(t["stops"])
        print(f"31335: {n} stops generated")
        for s, tm in t["stops"].items():
            print(f"  {s}: {tm}")

    elif t["number"] == "31347":
        # AC EMU, Sealdah->Kalyani, express 6 stops
        t["stops"] = interpolate_stops("15:10", "16:32", EXPRESS_STATIONS, EXPRESS_OFFSETS)
        n = len(t["stops"])
        print(f"\n31347: {n} stops generated")
        for s, tm in t["stops"].items():
            print(f"  {s}: {tm}")

    elif t["number"] == "31343":
        # Bidhannagar Road->Kalyani, 17 stops
        t["stops"] = interpolate_stops("19:27", "20:36", BNXR_STATIONS, BNXR_OFFSETS)
        n = len(t["stops"])
        print(f"\n31343: {n} stops generated")
        for s, tm in t["stops"].items():
            print(f"  {s}: {tm}")


with open("kolkata_trains.json", "w") as f:
    json.dump(trains, f, indent=2)
print("\nSaved → kolkata_trains.json ✅")
