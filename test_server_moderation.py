import requests
import json
import time

# Wait for server to be ready
time.sleep(1)

test_comments = [
    "muttal",
    "loosu payale",
    "nice post",
    "punda",
    "hello friend",
    "idiot",
]

print("Testing server moderation (offline mode):\n")

for text in test_comments:
    try:
        response = requests.post(
            'http://localhost:3001/api/moderate/comment',
            json={'text': text},
            timeout=5
        )
        result = response.json()
        label = result.get('predictedLabel', 'N/A')
        action = result.get('recommendedAction', 'N/A')
        model = result.get('model', 'N/A')
        status = result.get('status', 'N/A')
        
        print(f"{text:20} -> {label:12} | {action:8} | {model:15} | status: {status}")
    except Exception as e:
        print(f"{text:20} -> ERROR: {str(e)[:50]}")

print("\nOffline mode test complete!")
