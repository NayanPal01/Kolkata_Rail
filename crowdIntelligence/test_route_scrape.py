"""Test scraping real route data from erail.in"""
import requests
import re

s = requests.Session()
headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
    'Referer': 'https://erail.in/',
}
s.get('https://erail.in/', headers=headers, timeout=10)

# Try various endpoints
urls = [
    'https://erail.in/rail/getTrainRoute.aspx?TrainNo=37217&DataSource=0&Language=0&Cache=true',
]
for url in urls:
    try:
        r = s.get(url, headers=headers, timeout=10)
        ct = r.headers.get('content-type', '')
        short = url.split("/")[-1][:60]
        print(f"URL: {short}")
        print(f"  Status: {r.status_code}, Len: {len(r.text)}, CT: {ct}")
        if r.status_code == 200:
            text = r.text[:2000]
            print(f"  Body: {text}")
        print()
    except Exception as e:
        print(f"  ERROR: {e}")
        print()

# Try the schedule page and look for XHR data
print("=" * 60)
print("Trying schedule page...")
r = s.get('https://erail.in/train-schedule/37217', headers=headers, timeout=15)
print(f"Status: {r.status_code}, Len: {len(r.text)}")

# Search for station codes or names in the HTML
from bs4 import BeautifulSoup
soup = BeautifulSoup(r.text, 'html.parser')

# Look at all divs with class containing "route" or "schedule"
for div in soup.find_all(['div', 'table', 'tr', 'td']):
    classes = div.get('class', [])
    class_str = ' '.join(classes) if classes else ''
    if any(k in class_str.lower() for k in ['route', 'schedule', 'station', 'stop']):
        text = div.get_text(strip=True)[:200]
        print(f"  CLASS={class_str}: {text}")

# Look for any element containing station codes like LLH, BWN, BDC
text = r.text
for pattern in [r'LLH|BQY|DKAE|SGU|GRP|BDC']:
    matches = re.findall(pattern, text)
    if matches:
        print(f"  Found station codes: {matches[:10]}")

# Check __VIEWSTATE or similar
for inp in soup.find_all('input'):
    iid = inp.get('id', '')
    val = inp.get('value', '')
    if 'route' in iid.lower() or 'schedule' in iid.lower() or 'data' in iid.lower():
        print(f"  Input {iid}: {val[:200]}")
