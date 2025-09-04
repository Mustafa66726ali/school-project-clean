import os
import re
import sys
import time
from typing import Optional, Tuple

import requests
from bs4 import BeautifulSoup

try:
    from dotenv import load_dotenv
except Exception:
    load_dotenv = None

BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:5000")
LOGIN_URL = f"{BASE_URL}/login"
TEACHERS_URL = f"{BASE_URL}/teachers/"

# Default admin credentials fallbacks used in prior scripts
DEFAULT_EMAIL_CANDIDATES = [
    os.environ.get("ADMIN_EMAIL"),
    "admin@example.com",
    "admin@school.edu",
    "admin@madrasaty.local",
    "admin@localhost",
]
DEFAULT_PASSWORD_CANDIDATES = [
    os.environ.get("ADMIN_PASSWORD"),
    os.environ.get("PASSWORD"),
    "hghg123hg",
    "admin1234",
    "admin123",
]

TARGET_TEACHER_ID = os.environ.get("SMOKE_TEACHER_ID")

REQUIRED_SELECTORS = [
    "#salaryPaymentForm",
    "#addSalaryModal",
    "#bonusPaymentForm",
    "#advanceForm",
    "#viewBonusesModal",
    "#viewPaymentsModal",
    "#viewAdvancesModal",
]


def debug(msg: str) -> None:
    print(f"[SMOKE] {msg}")


def login(session: requests.Session) -> Tuple[bool, str]:
    emails = [e for e in DEFAULT_EMAIL_CANDIDATES if e]
    pwds = [p for p in DEFAULT_PASSWORD_CANDIDATES if p]
    if not emails or not pwds:
        debug("No admin credentials provided or known fallbacks available.")
    for email in emails or [""]:
        for pwd in pwds or [""]:
            try:
                debug(f"Attempt login with {email!r}")
                r = session.post(
                    LOGIN_URL,
                    data={"email": email, "password": pwd},
                    allow_redirects=False,
                    timeout=10,
                )
                debug(f"Login status: {r.status_code}")
                # Flask typically redirects after successful login
                if r.status_code in (301, 302, 303, 307, 308):
                    debug("Login likely successful (redirect observed)")
                    return True, email
                # If same page returned, maybe login failed; continue
            except Exception as e:
                debug(f"Login error: {e}")
    return False, ""


def find_any_teacher_view(session: requests.Session) -> Optional[str]:
    """Return the absolute URL of the first teacher view page found, else None."""
    try:
        r = session.get(TEACHERS_URL, timeout=15)
        debug(f"GET /teachers/ -> {r.status_code}")
        if r.status_code != 200:
            return None
        soup = BeautifulSoup(r.text, "html.parser")
        for a in soup.find_all("a", href=True):
            href = a["href"]
            # Accept absolute or relative, match /teachers/view/<id>
            if re.search(r"/teachers/view/\d+", href):
                if href.startswith("http"):
                    return href
                return f"{BASE_URL}{href}"
    except Exception as e:
        debug(f"Error scanning teachers index: {e}")
    return None


def ensure_teacher_view_url(session: requests.Session) -> Optional[str]:
    if TARGET_TEACHER_ID:
        return f"{BASE_URL}/teachers/view/{TARGET_TEACHER_ID}"
    return find_any_teacher_view(session)


def check_selectors(html: str) -> list:
    soup = BeautifulSoup(html, "html.parser")
    missing = []
    for sel in REQUIRED_SELECTORS:
        if not soup.select_one(sel):
            missing.append(sel)
    return missing


def main() -> int:
    if load_dotenv:
        load_dotenv()
    with requests.Session() as s:
        ok, who = login(s)
        if not ok:
            print("FAIL: Unable to login as admin. Set ADMIN_EMAIL/ADMIN_PASSWORD in .env")
            return 2
        debug(f"Logged in as {who}")

        view_url = ensure_teacher_view_url(s)
        if not view_url:
            print("FAIL: Could not find a teacher view page. Consider setting SMOKE_TEACHER_ID.")
            return 3
        debug(f"Teacher view URL: {view_url}")

        r = s.get(view_url, timeout=20)
        debug(f"GET view -> {r.status_code}, {len(r.text)} bytes")
        if r.status_code != 200:
            print(f"FAIL: Teacher view returned status {r.status_code}")
            return 4

        missing = check_selectors(r.text)
        if missing:
            print("FAIL: Missing required elements:")
            for sel in missing:
                print(f" - {sel}")
            return 5

        print("PASS: Teacher view smoke test OK. All required elements are present.")
        return 0


if __name__ == "__main__":
    sys.exit(main())
