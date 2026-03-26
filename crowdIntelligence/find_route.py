"""Find route data in erail.in schedule page"""
import requests, re

s = requests.Session()
h = {'User-Agent': 'Mozilla/5.0', 'Accept-Encoding': 'identity'}
s.get('https://erail.in/', headers=h, timeout=10)
r = s.get('https://erail.in/train-schedule/37217', headers=h, timeout=15)
text = r.text

# Search for key function names
for p in ['ProcessRouteData', 'ProcessData', 'GetRoute', 'routeInfo', 
          'ClearRoute', 'TrainRoute', 'getSchedule', 'LoadRoute',
          'stationList', 'RouteData', 'IRCTCRoute']:
    if p in text:
        idx = text.index(p)
        print(f"FOUND '{p}' at {idx}:")
        print(text[max(0,idx-100):idx+500])
        print("---")

# Look for any JS variable assignments with tilde data
tilde_data = re.findall(r'["\']([^"\']*~[^"\']*~[^"\']*~[^"\']{20,})["\']', text)
for d in tilde_data[:5]:
    print("TILDE DATA:", d[:500])
    print("---")

# Look for $.ajax or fetch calls
ajax = re.findall(r'(?:ajax|fetch|getJSON|get)\s*\(\s*["\']([^"\']+)["\']', text)
for a in ajax[:10]:
    print("AJAX URL:", a)
