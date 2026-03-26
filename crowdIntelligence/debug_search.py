import httpx, json
client = httpx.Client(timeout=60.0)

routes = [
    ("Sealdah", "Kalyani Simanta"),
    ("Howrah Jn", "Barddhaman"),
    ("Howrah", "Bandel"),
    ("Sealdah", "Naihati"),
    ("Sealdah", "Barrackpore"),
]

for fr, to in routes:
    r = client.post("http://localhost:8000/api/trains/search", json={"from_station": fr, "to_station": to})
    if r.status_code == 200:
        d = r.json()
        nd = len(d.get("direct", []))
        nr = len(d.get("reverse", []))
        print(f"{fr} -> {to}: Direct={nd}, Reverse={nr}")
        if nd > 0:
            t = d["direct"][0]
            print(f"  First: {t['number']} dep={t['depart']} arr={t['arrive']}")
    else:
        print(f"{fr} -> {to}: {r.status_code} {r.text[:80]}")
