import requests
import json

try:
    url = "http://localhost:8001/api/complaint/process"
    payload = {
        "complaint_text": "Train mein kisi ne mujhe coach S4 mein dhakka diya aur galat tarike se touch kiya. Train 37217 thi",
        "complainant": {
            "name": "Anonymous User",
            "age": "Unknown",
            "gender": "Unknown",
            "phone": "Not Provided",
            "address": "Not Provided",
            "id_proof": "Not Provided"
        }
    }
    response = requests.post(url, json=payload)
    print("STATUS:", response.status_code)
    try:
        print("BODY:", json.dumps(response.json(), indent=2))
    except:
        print("BODY:", response.text)
except Exception as e:
    print("ERROR:", e)
