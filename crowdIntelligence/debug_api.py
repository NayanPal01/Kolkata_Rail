import httpx, json
client = httpx.Client(timeout=60.0)

# Check stations
r = client.get("http://localhost:8000/api/stations")
d = r.json()
print(f"Stations source: {d.get('source')}")
print(f"Station count: {len(d.get('stations', []))}")
if d.get('stations'):
    print(f"First 10: {d['stations'][:10]}")
else:
    print("Empty stations!")

# Check health
r2 = client.get("http://localhost:8000/health")
print(f"\nHealth: {r2.json()}")

# Direct Neo4j test
r3 = client.get("http://localhost:8000/api/stats")
print(f"\nStats: {json.dumps(r3.json(), indent=2)}")
