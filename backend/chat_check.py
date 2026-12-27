"""Chat with the /chat endpoint from the terminal. Usage: chat_check.py [base url]"""
import json
import sys

import httpx2

base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
profile = {"diet": "veg", "allergens": ["peanut"], "city": "Pune", "budget": 500}

with httpx2.Client(timeout=120) as http:
    reply = http.post(f"{base}/api/eval/token", json=profile)
    reply.raise_for_status()
    headers = {"Authorization": f"Bearer {reply.json()['token']}"}
    while (text := input("\nYou: ").strip()) != "quit":
        if not text:
            continue
        body = {"message": text, "chat_id": "check"}
        with http.stream("POST", f"{base}/chat", json=body, headers=headers) as response:
            if response.status_code != 200:
                print("HTTP", response.status_code, response.read().decode())
                continue
            for line in response.iter_lines():
                if line.startswith("data: "):
                    event = json.loads(line[6:])
                    if event["type"] != "token":  # tokens repeat the final reply
                        print(event)