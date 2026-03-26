"""
Fix trains that only have 2 stops (origin/dest) by interpolating
from reference trains on the same route.
"""
import json

with open("kolkata_trains.json", "r") as f:
    trains = json.load(f)

# ── Reference station sequences for each route ──

# Kalyani Simanta -> Sealdah (reverse of full 21-stop line)
KLYM_SDAH_STATIONS = [
    "Kalyani Simanta","Kalyani Ghoshpara","Kalyani Silpanchal","Kalyani",
    "Kanchrapara","Halisahar","Naihati Jn","Kankinara","Jagaddal",
    "Shyamnagar","Ichhapur","Palta","Barrackpore","Titagarh",
    "Khardaha","Sodpur","Agarpara","Belgharia","Dum Dum Jn",
    "Bidhan Nagar Road","Sealdah"
]
KLYM_SDAH_OFFSETS = [0,3,6,10,15,19,25,28,30,34,38,41,44,48,51,55,58,61,66,72,80]

# Sealdah -> Kalyani Simanta (full 21-stop)
SDAH_KLYM_STATIONS = [
    "Sealdah","Bidhan Nagar Road","Dum Dum Jn","Belgharia","Agarpara",
    "Sodpur","Khardaha","Titagarh","Barrackpore","Palta",
    "Ichhapur","Shyamnagar","Jagaddal","Kankinara","Naihati Jn",
    "Halisahar","Kanchrapara","Kalyani","Kalyani Silpanchal",
    "Kalyani Ghoshpara","Kalyani Simanta"
]
SDAH_KLYM_OFFSETS = [0,8,12,17,20,23,27,30,34,37,40,44,48,50,61,65,69,74,77,80,92]

# Kalyani -> Sealdah (shorter, ends at Kalyani not Simanta)
KYI_SDAH_STATIONS = [
    "Kalyani","Kanchrapara","Halisahar","Naihati Jn","Kankinara","Jagaddal",
    "Shyamnagar","Ichhapur","Palta","Barrackpore","Titagarh",
    "Khardaha","Sodpur","Agarpara","Belgharia","Dum Dum Jn",
    "Bidhan Nagar Road","Sealdah"
]
KYI_SDAH_OFFSETS = [0,5,9,15,18,20,24,28,31,34,38,41,45,48,51,56,62,70]

# Barrackpore -> Sealdah
BP_SDAH_STATIONS = [
    "Barrackpore","Titagarh","Khardaha","Sodpur","Agarpara",
    "Belgharia","Dum Dum Jn","Bidhan Nagar Road","Sealdah"
]
BP_SDAH_OFFSETS = [0,4,7,11,14,17,22,28,36]

# Naihati -> Sealdah
NH_SDAH_STATIONS = [
    "Naihati Jn","Kankinara","Jagaddal","Shyamnagar","Ichhapur",
    "Palta","Barrackpore","Titagarh","Khardaha","Sodpur",
    "Agarpara","Belgharia","Dum Dum Jn","Bidhan Nagar Road","Sealdah"
]
NH_SDAH_OFFSETS = [0,3,5,9,13,16,19,23,26,30,33,36,41,47,55]

# Bandel -> Howrah (chord)
BDC_HWH_STATIONS = [
    "Bandel Jn","Hooghly","Chuchura","Chandan Nagar","Mankundu",
    "Bhadreshwar","Baidyabati","Seoraphuli Jn","Shrirampur","Rishra",
    "Konnagar","Hind Motor","Uttarpara","Bally","Belur","Liluah","Howrah Jn"
]
BDC_HWH_OFFSETS = [0,3,6,9,12,16,19,23,26,30,34,37,40,43,46,50,58]

# Barddhaman -> Howrah (main line - simplified key stops)
BWN_HWH_STATIONS = [
    "Barddhaman","Gangpur","Saktigarh","Palsit","Rasulpur","Nimo","Memari",
    "Bagila","Debipur","Bainchi","Bainchigram","Simlagarh","Pundooah",
    "Khanyan","Talandu","Magra","Adi Saptagram","Bandel Jn",
    "Hooghly","Chuchura","Chandan Nagar","Mankundu","Bhadreshwar",
    "Baidyabati","Seoraphuli Jn","Shrirampur","Rishra","Konnagar",
    "Hind Motor","Uttarpara","Bally","Belur","Liluah","Howrah Jn"
]
BWN_HWH_OFFSETS = [
    0,5,10,15,19,23,27,31,35,39,42,46,50,55,59,63,67,72,
    76,79,82,85,89,92,96,100,103,107,110,113,116,120,124,130
]

# Shantipur -> Sealdah (goes through Kalyani)
STB_SDAH_STATIONS = [
    "Shantipur","Bathna Krittibas","Phulia","Habibpur",
    "Kalinarayanpur Jn","Payradanga","Chakdaha","Palpara","Simurali",
    "Kalyani Simanta","Kalyani Ghoshpara","Kalyani Silpanchal","Kalyani",
    "Kanchrapara","Halisahar","Naihati Jn","Kankinara","Jagaddal",
    "Shyamnagar","Ichhapur","Palta","Barrackpore","Titagarh",
    "Khardaha","Sodpur","Agarpara","Belgharia","Dum Dum Jn",
    "Bidhan Nagar Road","Sealdah"
]
STB_SDAH_OFFSETS = [
    0,5,10,15,20,25,30,35,40,48,51,54,58,63,67,73,76,78,
    82,86,89,92,96,99,103,106,109,114,120,128
]

# Ranaghat -> Sealdah (goes through Kalyani)
RHA_SDAH_STATIONS = [
    "Ranaghat Jn","Santipur","Bathna Krittibas","Phulia","Habibpur",
    "Kalinarayanpur Jn","Payradanga","Chakdaha","Palpara","Simurali",
    "Kalyani Simanta","Kalyani Ghoshpara","Kalyani Silpanchal","Kalyani",
    "Kanchrapara","Halisahar","Naihati Jn","Kankinara","Jagaddal",
    "Shyamnagar","Ichhapur","Palta","Barrackpore","Titagarh",
    "Khardaha","Sodpur","Agarpara","Belgharia","Dum Dum Jn",
    "Bidhan Nagar Road","Sealdah"
]
# There's no "Santipur" station in existing data; use "Shantipur" if that's it
# Actually Ranaghat trains may have slightly different stops. Let me check existing ones.

# Katwa -> Howrah
KWAE_HWH_OFFSETS_APPROX = list(range(0, 180, 4))[:45]  # rough 45 stops

# Barddhaman -> Howrah (short, 7 stops express)
BWN_HWH_SHORT = [
    "Barddhaman","Memari","Pundooah","Bandel Jn","Bhadreshwar",
    "Seoraphuli Jn","Howrah Jn"
]
BWN_HWH_SHORT_OFFSETS = [0, 20, 40, 55, 67, 78, 95]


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


def pick_template(train):
    """Pick the right station/offset template based on origin/dest."""
    orig = train["origin"]
    dest = train["dest"]
    
    # Kalyani Simanta -> Sealdah
    if "Kalyani Simanta" in orig and "Sealdah" in dest:
        return KLYM_SDAH_STATIONS, KLYM_SDAH_OFFSETS
    # Kalyani -> Sealdah
    if "Kalyani" in orig and "Sealdah" in dest:
        return KYI_SDAH_STATIONS, KYI_SDAH_OFFSETS
    # Sealdah -> Kalyani Simanta
    if "Sealdah" in orig and "Kalyani Simanta" in dest:
        return SDAH_KLYM_STATIONS, SDAH_KLYM_OFFSETS
    # Barrackpore -> Sealdah
    if "Barrackpore" in orig and "Sealdah" in dest:
        return BP_SDAH_STATIONS, BP_SDAH_OFFSETS
    # Naihati -> Sealdah
    if "Naihati" in orig and "Sealdah" in dest:
        return NH_SDAH_STATIONS, NH_SDAH_OFFSETS
    # Bandel -> Howrah
    if "Bandel" in orig and "Howrah" in dest:
        return BDC_HWH_STATIONS, BDC_HWH_OFFSETS
    # Barddhaman -> Howrah
    if "Barddhaman" in orig and "Howrah" in dest:
        return BWN_HWH_STATIONS, BWN_HWH_OFFSETS
    # Shantipur -> Sealdah
    if "Shantipur" in orig and "Sealdah" in dest:
        return STB_SDAH_STATIONS, STB_SDAH_OFFSETS
    # Ranaghat -> Sealdah (reverse the SDAH->RHA path isn't stored, use STB reversed minus Shantipur prefix)
    if "Ranaghat" in orig and "Sealdah" in dest:
        return RHA_SDAH_STATIONS, [0,5,10,15,20,25,30,35,40,48,51,54,58,63,67,73,76,78,82,86,89,92,96,99,103,106,109,114,120,125,130]
    # Bandel -> Memari (short section)
    if "Bandel" in orig and "Memari" in dest:
        stns = ["Bandel Jn","Adi Saptagram","Magra","Talandu","Khanyan","Pundooah","Simlagarh","Bainchigram","Bainchi","Debipur","Bagila","Memari"]
        offs = [0,5,10,15,20,25,30,35,40,45,50,55]
        return stns, offs
    # Katwa -> Howrah (long line via Bandel)
    if "Katwa" in orig and "Howrah" in dest:
        stns = ["Katwa Jn","Dainhat","Agradwip","Patuli","Belerhaat","Samudragarh","Jamalpur","Purbasthali","Ambika Kalna","Nalikul","Dadpur","Guptipara","Tribeni","Bandel Jn","Hooghly","Chuchura","Chandan Nagar","Mankundu","Bhadreshwar","Baidyabati","Seoraphuli Jn","Shrirampur","Rishra","Konnagar","Hind Motor","Uttarpara","Bally","Belur","Liluah","Howrah Jn"]
        offs = list(range(0, 150, 5))[:30]
        return stns, offs
    
    return None, None


fixed = 0
skipped = 0
for t in trains:
    n_stops = len(t.get("stops", {}))
    if n_stops > 2:
        continue  # already has real stops

    stations, offsets = pick_template(t)
    if stations and offsets:
        t["stops"] = interpolate_stops(t["depart"], t["arrive"], stations, offsets)
        fixed += 1
        n = len(t["stops"])
        print(f"  Fixed {t['number']} ({t['origin']} -> {t['dest']}) -> {n} stops")
    else:
        skipped += 1
        print(f"  Skip  {t['number']} ({t['origin']} -> {t['dest']}) — no template")


with open("kolkata_trains.json", "w") as f:
    json.dump(trains, f, indent=2)

print(f"\nFixed: {fixed}, Skipped: {skipped}")
print("Saved -> kolkata_trains.json")
