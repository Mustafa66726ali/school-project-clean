# -*- coding: utf-8 -*-
import requests
import os

BASE_URL = os.environ.get('APP_BASE_URL', 'http://127.0.0.1:5000')
LOGIN_URL = f"{BASE_URL}/login"
SUMMARY_URL = f"{BASE_URL}/accounting/api/summary"
ADD_BONUS_URL = f"{BASE_URL}/teachers/add_bonus/1"
GIVE_ADVANCE_URL = f"{BASE_URL}/teachers/give_advance/1"

s = requests.Session()

print('Logging in...')
r = s.post(LOGIN_URL, data={'email': 'admin@school.com', 'password': 'hghg123hg'}, allow_redirects=True)
print('login status', r.status_code, 'final', r.url)
print('cookies', s.cookies.get_dict())

r = s.get(SUMMARY_URL)
print('summary', r.status_code, r.headers.get('Content-Type'))
print('summary json', r.json())

print('Posting bonus...')
rb = s.post(ADD_BONUS_URL, json={'amount': 2, 'reason': 'اختبار سريع', 'notes': ''})
print('bonus status', rb.status_code)
try:
    print('bonus json', rb.json())
except Exception:
    print('bonus text', rb.text[:200])

print('Posting advance...')
ra = s.post(GIVE_ADVANCE_URL, json={'amount': 1, 'notes': 'اختبار سريع'})
print('advance status', ra.status_code)
try:
    print('advance json', ra.json())
except Exception:
    print('advance text', ra.text[:200])
