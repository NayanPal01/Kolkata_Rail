import requests
r = requests.post('http://localhost:8000/api/trains/search', json={'from_station':'Sealdah','to_station':'Kalyani'}).json()
print(f'Sealdah->Kalyani: Direct={r["total_direct"]} Reverse={r["total_reverse"]}')

r2 = requests.post('http://localhost:8000/api/trains/search', json={'from_station':'Sealdah','to_station':'Kalyani Simanta'}).json()
print(f'Sealdah->Kalyani Simanta: Direct={r2["total_direct"]} Reverse={r2["total_reverse"]}')

r3 = requests.get('http://localhost:8000/api/stats').json()
print(f'Stats: trains={r3.get("total_trains")}, stations={r3.get("total_stations")}, reports={r3.get("total_reports")}')

print('\nReverse trains (Kalyani Simanta -> Sealdah):')
for t in r2['reverse_trains']:
    print(f'  {t["number"]} | {t["depart"]}-{t["arrive"]} | {t["badge"]}')
