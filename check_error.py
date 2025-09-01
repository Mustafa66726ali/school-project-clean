#!/usr/bin/env python3
import requests

try:
    response = requests.get('http://127.0.0.1:5000/accounting/', timeout=5)
    print(f"Status Code: {response.status_code}")
    if response.status_code == 500:
        print("Internal Server Error detected")
        print("Response content:")
        print(response.text)
except Exception as e:
    print(f"Error: {e}")
