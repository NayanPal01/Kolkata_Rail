"""
Nirbhaya Sathi 2.0 — Test Suite
Tests all new AI-powered endpoints and features
Run: python test_nirbhaya_2.0.py
"""

import json
import requests
from datetime import datetime

BASE_URL = "http://localhost:8001"

def test_header(name: str):
    print(f"\n{'='*60}")
    print(f"  TEST: {name}")
    print(f"{'='*60}\n")

def print_response(resp_json: dict, max_depth=2):
    """Pretty-print JSON responses."""
    print(json.dumps(resp_json, indent=2)[:1000] + "..." if len(json.dumps(resp_json)) > 1000 else json.dumps(resp_json, indent=2))

# ─────────────────────────────────────────────────────────────────
# TEST 1: AI SUGGESTION ENGINE
# ─────────────────────────────────────────────────────────────────
def test_suggestions():
    test_header("AI Complaint Categorization & Suggestions")
    
    test_cases = [
        {
            "complaint": "A man pushed me hard when I was getting on the train at Sealdah platform. He was very aggressive and violent.",
            "description": "Physical Assault Case",
        },
        {
            "complaint": "While traveling in train 28362 from Sealdah to Barasat, an unknown man started touching me inappropriately in the crowded coach. I felt unsafe.",
            "description": "Sexual Harassment Case",
        },
        {
            "complaint": "Someone stole my wallet and mobile phone while I was traveling in the train. They pushed me and snatched my phone from my hands.",
            "description": "Theft + Chain Snatching Mixed",
        },
    ]
    
    for test in test_cases:
        print(f"\n📌 {test['description']}")
        print(f"Input: {test['complaint']}\n")
        
        try:
            resp = requests.post(
                f"{BASE_URL}/ai/suggest-categories",
                json={"complaint_text": test['complaint'], "language": "en"}
            )
            if resp.status_code == 200:
                data = resp.json()
                print(f"✅ Primary Category: {data['primary_category'].upper()}")
                print(f"   Confidence: {data['confidence']*100:.0f}%")
                print(f"   Severity: {data['severity']}")
                print(f"   Reasoning: {data['reasoning']}\n")
                print(f"   Options for User:")
                for i, opt in enumerate(data['options'], 1):
                    mark = "⭐" if opt['type'] == 'primary' else ""
                    print(f"   {i}. {opt['label']} {mark}")
                    print(f"      {opt['description']}")
            else:
                print(f"❌ Error: {resp.status_code} - {resp.text}")
        except Exception as e:
            print(f"❌ Exception: {e}")


# ─────────────────────────────────────────────────────────────────
# TEST 2: SMART TRAIN DETECTION
# ─────────────────────────────────────────────────────────────────
def test_train_detection():
    test_header("Smart Train Detection from Natural Language")
    
    test_cases = [
        {
            "message": "I was in train 28362 yesterday",
            "description": "Explicit train number",
        },
        {
            "message": "The incident happened in the train from Sealdah to Barasat at 3:15 PM",
            "description": "Route and time extraction",
        },
        {
            "message": "I was traveling from Howrah to Naihati around 2 PM today",
            "description": "Different route",
        },
        {
            "message": "Train number was 37211 from Bandel to somewhere around 4 PM",
            "description": "Mixed explicit + route",
        },
    ]
    
    for test in test_cases:
        print(f"\n📌 {test['description']}")
        print(f"Input: {test['message']}\n")
        
        try:
            resp = requests.post(
                f"{BASE_URL}/ai/detect-train",
                json={"message": test['message']}
            )
            if resp.status_code == 200:
                data = resp.json()
                if data['detected']:
                    print(f"✅ Train Detected!")
                    print(f"   Number: {data['train_number']}")
                    print(f"   Name: {data['train_name']}")
                    print(f"   Method: {data['detected_by']}")
                    if data['from_station']:
                        print(f"   Route: {data['from_station']} → {data['to_station']}")
                    if data['confidence']:
                        print(f"   Confidence: {data['confidence']*100:.0f}%")
                    if data['alternatives']:
                        print(f"   Alternatives:")
                        for alt in data['alternatives'][:2]:
                            print(f"     - {alt['train_number']} ({alt['train_name']})")
                else:
                    print(f"⚠️  No train detected in message")
            else:
                print(f"❌ Error: {resp.status_code}")
        except Exception as e:
            print(f"❌ Exception: {e}")


# ─────────────────────────────────────────────────────────────────
# TEST 3: RESOURCE LOOKUP
# ─────────────────────────────────────────────────────────────────
def test_resources():
    test_header("Resource Lookup by Crime Type")
    
    crime_types = [
        "sexual_harassment",
        "physical_assault",
        "theft",
    ]
    
    for crime_type in crime_types:
        print(f"\n📌 Crime Type: {crime_type.replace('_', ' ').title()}\n")
        
        try:
            resp = requests.post(
                f"{BASE_URL}/resources",
                json={
                    "crime_type": crime_type,
                    "include_police_stations": True,
                    "include_helplines": True,
                    "include_legal_info": True,
                }
            )
            if resp.status_code == 200:
                data = resp.json()
                
                if data.get('primary_authority'):
                    print(f"✅ Primary Authority: {data['primary_authority']['name']}")
                    print(f"   Contact: {data['primary_authority'].get('main_number', data['primary_authority'].get('emergency'))}")
                
                if data.get('police_stations'):
                    print(f"\n📍 Nearby Police Stations ({len(data['police_stations'])}):")
                    for station in data['police_stations'][:2]:
                        print(f"   • {station['name']} - {station['phone']}")
                
                if data.get('legal_info'):
                    legal = data['legal_info']
                    if legal.get('your_rights'):
                        print(f"\n⚖️ Your Legal Rights:")
                        for right in legal['your_rights'][:2]:
                            print(f"   • {right}")
                
                if data.get('compensation_info'):
                    comp = data['compensation_info']
                    print(f"\n💵 Compensation:")
                    if comp.get('amount_range'):
                        for level, amount in list(comp['amount_range'].items())[:1]:
                            print(f"   • {amount}")
                
                if data.get('safety_tips'):
                    tips = data['safety_tips']
                    if tips.get('if_harassed'):
                        print(f"\n🆘 If Harassed:")
                        for tip in tips['if_harassed'][:2]:
                            print(f"   • {tip}")
            else:
                print(f"❌ Error: {resp.status_code}")
        except Exception as e:
            print(f"❌ Exception: {e}")


# ─────────────────────────────────────────────────────────────────
# TEST 4: FULL FIR CONVERSATION FLOW
# ─────────────────────────────────────────────────────────────────
def test_fir_flow():
    test_header("Full FIR Creation Flow (Multi-turn Conversation)")
    
    # Step 1: Start complaint
    print("✨ Step 1: User describes complaint\n")
    start_msg = "I was sexually harassed in train 28362 yesterday at 3 PM. A man touched me inappropriately in the train from Sealdah to Barasat. My name is Priya Sharma, I'm 24 years old."
    
    try:
        resp = requests.post(
            f"{BASE_URL}/fir/start",
            json={"message": start_msg}
        )
        
        if resp.status_code == 200:
            data = resp.json()
            session_id = data['session_id']
            print(f"✅ Session Created: {session_id}")
            print(f"Status: {data['status']}")
            print(f"Message: {data['message'][:200]}...")
            
            # Step 2: Answer questions
            if data['status'] == 'asking':
                print(f"\n✨ Step 2: Bot asks for missing field: {data['field']}")
                
                # Provide answer
                reply_msg = "My phone number is 9876543210"
                print(f"User replies: {reply_msg}\n")
                
                resp = requests.post(
                    f"{BASE_URL}/fir/reply",
                    json={
                        "session_id": session_id,
                        "message": reply_msg
                    }
                )
                
                if resp.status_code == 200:
                    reply_data = resp.json()
                    print(f"✅ Reply processed")
                    print(f"Next field: {reply_data['field']}")
                    print(f"Message: {reply_data['message'][:200]}...")
                    
                    # Step 3: Check session status
                    print(f"\n✨ Step 3: Check FIR status\n")
                    resp = requests.get(f"{BASE_URL}/fir/status/{session_id}")
                    if resp.status_code == 200:
                        status = resp.json()
                        print(f"✅ Session Status:")
                        print(f"   Phase: {status['phase']}")
                        print(f"   Is Complete: {status['is_complete']}")
                        print(f"   Collected Fields: {', '.join(status['collected_fields'][:5])}...")
                        
                else:
                    print(f"❌ Error in reply: {resp.status_code}")
        else:
            print(f"❌ Error starting FIR: {resp.status_code}")
    except Exception as e:
        print(f"❌ Exception: {e}")


# ─────────────────────────────────────────────────────────────────
# TEST 5: POLICE STATION LOOKUP
# ─────────────────────────────────────────────────────────────────
def test_police_station():
    test_header("Find Nearest Police Station")
    
    locations = [None, "Sealdah", "Barasat"]
    
    for location in locations:
        print(f"\n📍 Location: {location or 'Default (Howrah)'}\n")
        
        try:
            params = {} if not location else {"location": location}
            resp = requests.get(f"{BASE_URL}/police-station", params=params)
            
            if resp.status_code == 200:
                data = resp.json()
                print(f"✅ {data['station_name']}")
                print(f"   📍 Address: {data['address']}")
                print(f"   📞 Phone: {data['phone']}")
                if data.get('is_24x7'):
                    print(f"   ⏰ Hours: 24/7")
                if data.get('services'):
                    print(f"   Services: {', '.join(data['services'][:2])}")
            else:
                print(f"❌ Error: {resp.status_code}")
        except Exception as e:
            print(f"❌ Exception: {e}")


# ─────────────────────────────────────────────────────────────────
# TEST 6: FIR SUMMARY GENERATION
# ─────────────────────────────────────────────────────────────────
def test_fir_summary():
    test_header("Generate FIR Checkout Summary")
    
    print("⚠️  Note: Requires completed FIR session\n")
    print("This endpoint generates:")
    print("  • FIR Number (format: GRP/HWH/YYYY/MMDD/HHMMSS)")
    print("  • Tracking Reference (RM-YYYYMMDD-XXXXXX)")
    print("  • Follow-up Date (7 days from filing)")
    print("  • Authority Information (GRP details)")
    print("  • Compensation Eligibility")
    print("  • CPGRAMS Portal Link")
    print("  • Available Languages for Output")
    

# ─────────────────────────────────────────────────────────────────
# MAIN TEST RUNNER
# ─────────────────────────────────────────────────────────────────
def main():
    print("\n" + "="*60)
    print("  NIRBHAYA SATHI 2.0 — TEST SUITE")
    print("="*60)
    print(f"  Running: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  Base URL: {BASE_URL}")
    print("="*60)
    
    print("\n⏳ Note: Make sure NirbhayaSathi backend is running on port 8001")
    print("Start with: python -m uvicorn main:app --port 8001\n")
    
    # Run tests
    try:
        test_suggestions()
        test_train_detection()
        test_resources()
        test_police_station()
        test_fir_flow()
        test_fir_summary()
    except requests.exceptions.ConnectionError:
        print("\n❌ CONNECTION ERROR")
        print("Make sure NirbhayaSathi backend is running on port 8001")
        print("Command: cd NirbhayaSathi && python -m uvicorn main:app --port 8001")
    except Exception as e:
        print(f"\n❌ UNEXPECTED ERROR: {e}")
    
    print("\n" + "="*60)
    print("  TEST SUITE COMPLETE")
    print("="*60 + "\n")


if __name__ == "__main__":
    main()
