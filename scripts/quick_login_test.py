# -*- coding: utf-8 -*-
import requests

BASE_URL = 'http://127.0.0.1:5000'
LOGIN_URL = f"{BASE_URL}/login"
SUMMARY_URL = f"{BASE_URL}/accounting/api/summary"

s = requests.Session()

print('POST to', LOGIN_URL)
r = s.post(LOGIN_URL, data={'email': 'admin@school.com', 'password': 'hghg123hg'}, allow_redirects=True)
print('status', r.status_code)
print('final url', r.url)
print('history', [h.status_code for h in r.history])
print('cookies after login', s.cookies.get_dict())
print('set-cookie', r.headers.get('Set-Cookie'))

rs = s.get(SUMMARY_URL, allow_redirects=True)
print('summary status', rs.status_code)
print('summary url', rs.url)
print('summary content-type', rs.headers.get('Content-Type'))
print('summary text snippet:', rs.text[:200])
try:
    print('summary json:', rs.json())
except Exception as e:
    print('summary json decode error:', e)
