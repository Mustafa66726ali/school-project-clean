# -*- coding: utf-8 -*-
"""
End-to-end test for teacher bonus and advance flows for teacher ID 1.
- Logs in as admin using email/password as per auth_controller.py
- Captures accounting summary before
- Pays a bonus and verifies summary deltas
- Gives an advance and verifies teacher response fields (UI-affecting ones)
NOTE: Based on current code, advances do NOT affect accounting summary totals directly.
"""
import os
import sys
import io
import time
import json
from typing import Tuple, Dict, Any

import requests
from dotenv import load_dotenv

# Ensure UTF-8 console
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# Load environment from .env if present
load_dotenv()

BASE_URL = os.environ.get('APP_BASE_URL', 'http://127.0.0.1:5000')
LOGIN_URL = f"{BASE_URL}/login"
SUMMARY_URL = f"{BASE_URL}/accounting/api/summary"
ADD_BONUS_URL = f"{BASE_URL}/teachers/add_bonus/1"
GIVE_ADVANCE_URL = f"{BASE_URL}/teachers/give_advance/1"

# Admin credentials from create_admin.py defaults (can be overridden via env)
ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL', 'admin@school.com')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD')  # optional; we will try fallbacks


def login_admin(session: requests.Session) -> bool:
    """Try multiple password candidates and verify login via summary JSON or dashboard access.
    Adds detailed diagnostics for troubleshooting.
    """
    # Candidates: env-provided password, then known defaults from repo scripts
    candidates = []
    if ADMIN_PASSWORD:
        candidates.append((ADMIN_EMAIL, ADMIN_PASSWORD))
    # Defaults found in repo scripts
    candidates.append((ADMIN_EMAIL, 'admin1234'))  # app/create_admin.py default
    candidates.append((ADMIN_EMAIL, 'admin123'))   # create_test_user.py default
    # Local known password fallback for current environment (remove if not needed)
    candidates.append((ADMIN_EMAIL, 'hghg123hg'))

    DASHBOARD_URL = f"{BASE_URL}/admin/dashboard"

    for email, pwd in candidates:
        print(f"Trying login for {email} ...")
        resp = session.post(LOGIN_URL, data={
            'email': email,
            'password': pwd,
        }, allow_redirects=True)
        try:
            print(f"  login POST status: {resp.status_code}")
            print(f"  final URL after login: {resp.url}")
            print(f"  history: {[h.status_code for h in resp.history]}")
            print(f"  cookies now: {session.cookies.get_dict()}")
        except Exception:
            pass

        # First verification: protected JSON endpoint
        try:
            r = session.get(SUMMARY_URL, allow_redirects=True)
            ctype = r.headers.get('Content-Type', '')
            print(f"  summary GET -> {r.status_code}, ctype={ctype}, url={r.url}")
            if ctype and ctype.startswith('application/json'):
                js = r.json()
                if js.get('success') is True:
                    print(f"✓ Authenticated as {email} via summary endpoint")
                    return True
        except Exception as ex:
            print(f"  Error fetching summary for verification: {ex}")

        # Second verification: dashboard access without redirect to login
        try:
            d = session.get(DASHBOARD_URL, allow_redirects=True)
            print(f"  dashboard GET -> {d.status_code}, final={d.url}")
            if d.url.endswith('/admin/dashboard') and d.status_code == 200:
                print(f"✓ Authenticated as {email} via dashboard access")
                return True
        except Exception as ex:
            print(f"  Error fetching dashboard: {ex}")

        print(f"… Login attempt failed for {email}/{pwd}")
    print("✗ All login attempts failed. Set ADMIN_PASSWORD env or verify server auth.")
    return False


def get_summary(session: requests.Session) -> Dict[str, Any]:
    r = session.get(SUMMARY_URL, allow_redirects=True)
    try:
        r.raise_for_status()
    except Exception as ex:
        print(f"HTTP error when fetching summary: {ex}")
        print(f"Status: {r.status_code}")
        print(f"Headers: {dict(r.headers)}")
        print(f"Body: {r.text[:400]}")
        raise
    try:
        data = r.json()
    except Exception:
        print("Summary did not return JSON. Debug info:")
        print(f"Status: {r.status_code}")
        print(f"Headers: {dict(r.headers)}")
        print(f"Body (snippet): {r.text[:400]}")
        raise
    if not data.get('success', False):
        raise RuntimeError(f"Summary API did not return success: {data}")
    return data


def pretty_amount(v: float) -> str:
    try:
        return f"{float(v):,.0f}"
    except Exception:
        return str(v)


def main():
    s = requests.Session()

    print(f"Attempting login as {ADMIN_EMAIL} ...")
    if not login_admin(s):
        sys.exit(1)
    print("✓ Logged in successfully")

    print("Fetching baseline accounting summary ...")
    summary_before = get_summary(s)
    ab_before = float(summary_before.get('available_balance_pounds', 0.0))
    tb_before = float(summary_before.get('teacher_bonuses_pounds', 0.0))
    print(f"  available_balance_pounds: {pretty_amount(ab_before)}")
    print(f"  teacher_bonuses_pounds:  {pretty_amount(tb_before)}")

    # --- Pay Bonus ---
    bonus_amount_thousands = float(os.environ.get('TEST_BONUS_THOUSANDS', '5'))  # e.g., 5 (thousands)
    bonus_reason = os.environ.get('TEST_BONUS_REASON', 'حافز اختبار تلقائي')
    print(f"\nPaying bonus: {bonus_amount_thousands} (ألف ج.س) ...")
    rb = s.post(ADD_BONUS_URL, json={
        'amount': bonus_amount_thousands,
        'reason': bonus_reason,
        'notes': ''
    })
    try:
        data_b = rb.json()
    except Exception:
        data_b = {'raw': rb.text}
    if rb.status_code != 200 or not data_b.get('success'):
        print(f"✗ Bonus API failed: HTTP {rb.status_code} -> {data_b}")
        sys.exit(2)
    print("✓ Bonus API success:", data_b.get('message'))

    # Re-fetch accounting summary after bonus
    time.sleep(0.2)
    summary_after_bonus = get_summary(s)
    ab_after_b = float(summary_after_bonus.get('available_balance_pounds', 0.0))
    tb_after_b = float(summary_after_bonus.get('teacher_bonuses_pounds', 0.0))
    print("Accounting summary after bonus:")
    print(f"  available_balance_pounds: {pretty_amount(ab_after_b)}")
    print(f"  teacher_bonuses_pounds:  {pretty_amount(tb_after_b)}")

    # Expectations per current backend logic:
    # teacher_bonuses_pounds increases by the bonus amount provided
    # available_balance_pounds decreases by the same amount
    delta_tb = tb_after_b - tb_before
    delta_ab = ab_after_b - ab_before
    print(f"  Δ teacher_bonuses_pounds: {delta_tb}")
    print(f"  Δ available_balance_pounds: {delta_ab}")

    # Allow tiny float drift
    def approx_equal(a: float, b: float, tol: float = 1e-6) -> bool:
        return abs(a - b) <= tol

    expected_bonus_delta = bonus_amount_thousands  # backend sums same unit for teacher_bonuses_pounds
    if not approx_equal(delta_tb, expected_bonus_delta):
        print(f"✗ Unexpected teacher_bonuses_pounds delta. Expected {expected_bonus_delta}, got {delta_tb}")
        # Do not exit hard; continue to test advance
    else:
        print("✓ teacher_bonuses_pounds increased as expected")

    if not approx_equal(delta_ab, -expected_bonus_delta):
        print(f"✗ Unexpected available_balance_pounds delta. Expected {-expected_bonus_delta}, got {delta_ab}")
    else:
        print("✓ available_balance_pounds decreased as expected")

    # --- Give Advance ---
    advance_amount_thousands = float(os.environ.get('TEST_ADVANCE_THOUSANDS', '3'))
    advance_reason = os.environ.get('TEST_ADVANCE_NOTES', 'سلفية اختبار تلقائي')
    print(f"\nGiving advance: {advance_amount_thousands} (ألف ج.س) ...")
    ra = s.post(GIVE_ADVANCE_URL, json={
        'amount': advance_amount_thousands,
        'notes': advance_reason
    })
    try:
        data_a = ra.json()
    except Exception:
        data_a = {'raw': ra.text}

    if ra.status_code != 200 or not data_a.get('success'):
        print(f"✗ Advance API failed: HTTP {ra.status_code} -> {data_a}")
        sys.exit(3)

    print("✓ Advance API success:", data_a.get('message'))
    # Verify UI-impact fields present and sane
    required_fields = ['new_balance', 'remaining_advances']
    missing = [k for k in required_fields if k not in data_a]
    if missing:
        print(f"✗ Missing expected fields in advance response: {missing}")
    else:
        nb = float(data_a['new_balance'])
        ra_left = float(data_a['remaining_advances'])
        print(f"  new_balance (teacher available after advances): {pretty_amount(nb)} ألف ج.س")
        print(f"  remaining_advances (unpaid advances):          {pretty_amount(ra_left)} ألف ج.س")

    # Optionally observe accounting summary again (current backend likely unchanged by advances)
    try:
        summary_after_adv = get_summary(s)
        ab_after_a = float(summary_after_adv.get('available_balance_pounds', 0.0))
        tb_after_a = float(summary_after_adv.get('teacher_bonuses_pounds', 0.0))
        print("\nAccounting summary after advance (FYI):")
        print(f"  available_balance_pounds: {pretty_amount(ab_after_a)}")
        print(f"  teacher_bonuses_pounds:  {pretty_amount(tb_after_a)}")
    except Exception as ex:
        print(f"(Note) Could not fetch summary after advance: {ex}")

    print("\nE2E test completed.")


if __name__ == '__main__':
    main()
